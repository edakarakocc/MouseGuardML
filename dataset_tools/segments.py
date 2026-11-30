"""Tam pencereler, tıklama öncesi hareketler ve kaynak olay dilimleri."""

from bisect import bisect_left
from collections import Counter, defaultdict

from pool import SPLITS, read_events
from reference import as_original, calculate
from source import rows, write_json

WINDOWS = dict(
    zip(
        (
            "v2_window_2s",
            "v3_window_5s",
            "v4_window_10s",
            "v5_window_15s",
            "v6_window_30s",
        ),
        (2, 5, 10, 15, 30),
    )
)
FULL = "v1_full_session"
CLICK = "v7_click_based"
VARIANTS = [FULL, *WINDOWS, CLICK]
FIELDS = [
    "sample_id",
    "session_id",
    "participant_id",
    "group_id",
    "split",
    "source_phase",
    "label",
    "events_file",
    "first_row",
    "stop_row",
    "start_ms",
    "end_ms",
    "moves",
    "trigger_row",
    "click_counts_reliable",
]


def segment(out, accepted, assignment, cells):
    samples = {v: [] for v in VARIANTS}
    rejected = []
    for item in accepted:
        sid = item["session_id"]
        group, split = assignment[sid]
        events = read_events(out / item["events_file"])
        timed = [(e.t, i) for i, e in enumerate(events) if e.t is not None]
        times = [t for t, _ in timed]
        indices = [i for _, i in timed]
        move_ids = [i for i, e in enumerate(events) if e.kind == "move"]
        move_times = [events[i].t for i in move_ids]
        clicks = [i for i, e in enumerate(events) if e.kind == "click"]
        common = dict(
            session_id=sid,
            participant_id="",
            group_id=group,
            split=split,
            source_phase=item["source_phase"],
            label=item["label"],
            events_file=item["events_file"],
        )

        def reject(v, a, b, reason, moves="", trigger=""):
            rejected.append(
                dict(
                    session_id=sid,
                    split=split,
                    source_phase=item["source_phase"],
                    label=item["label"],
                    variant=v,
                    start_ms=a,
                    end_ms=b,
                    reason=reason,
                    moves=moves,
                    trigger_row=trigger,
                )
            )

        def add(v, lo, hi, a, b, reliable, trigger=""):
            m0, m1 = bisect_left(move_ids, lo), bisect_left(move_ids, hi)
            count = m1 - m0
            if v != FULL and count < 20:
                reject(v, a, b, "below_20_moves", count, trigger)
                return
            if len(set(move_times[m0:m1])) < 3:
                reject(v, a, b, "below_2_positive_deltas", count, trigger)
                return
            key = f"{v}/{sid}/{trigger if trigger != '' else a}"
            samples[v].append(
                dict(
                    common,
                    sample_id=key,
                    first_row=lo,
                    stop_row=hi,
                    start_ms=a,
                    end_ms=b,
                    moves=count,
                    trigger_row=trigger,
                    click_counts_reliable=int(reliable),
                )
            )

        add(
            FULL,
            0,
            len(events),
            times[0],
            times[-1],
            all(events[i].button != "unknown" for i in clicks),
        )
        for v, seconds in WINDOWS.items():
            width = seconds * 1000
            a = times[0]
            while a + width <= times[-1]:
                b = a + width
                left, right = bisect_left(times, a), bisect_left(times, b)
                lo, hi = indices[left], indices[right]
                # Untimed clicks can straddle either boundary. Only bracketed ones
                # inside a window have provable membership. Preserve the full source.
                before = indices[left - 1] + 1 if left else 0
                after = indices[right - 1] + 1 if right else 0
                ambiguous = any(events[i].kind == "click" for i in range(before, lo))
                ambiguous |= any(events[i].kind == "click" for i in range(after, hi))
                relevant = clicks[bisect_left(clicks, lo) : bisect_left(clicks, hi)]
                reliable = not ambiguous and all(
                    events[i].button != "unknown" for i in relevant
                )
                add(v, lo, hi, a, b, reliable)
                a = b
            if a < times[-1]:
                n = len(move_times) - bisect_left(move_times, a)
                reject(v, a, times[-1], "partial_tail", n)
        previous = -1
        for trigger in clicks:
            e = events[trigger]
            if e.button == "left":
                if e.t is None:
                    reject(CLICK, "", "", "no_click_clock", trigger=trigger)
                else:
                    a = max(
                        e.t - 5000, events[previous].t if previous >= 0 else times[0]
                    )
                    lo = max(previous + 1, indices[bisect_left(times, a)])
                    hi = indices[bisect_left(times, e.t)]
                    add(CLICK, min(lo, hi), hi, a, e.t, True, trigger)
            previous = trigger
    summaries = []
    for variant, sample_list in samples.items():
        directory = out / variant
        eligible = bool(sample_list) and all(
            r["click_counts_reliable"] for r in sample_list
        )
        for split in SPLITS:
            subset = [r for r in sample_list if r["split"] == split]
            rows(directory / f"{split}_segments.csv", FIELDS, subset)
            if eligible:
                # Keep the feature and segment rows in the same order.
                by_session = defaultdict(list)
                for r in subset:
                    by_session[r["session_id"]].append(r)
                feature_path = directory / f"{split}.csv"
                with feature_path.open("w", newline="", encoding="utf-8") as stream:
                    calculate(cells, []).to_csv(
                        stream, index=False, lineterminator="\n"
                    )
                    for group in by_session.values():
                        events = read_events(out / group[0]["events_file"])
                        records = []
                        for r in group:
                            selected = events[r["first_row"] : r["stop_row"]]
                            if variant == CLICK:
                                selected = [e for e in selected if e.kind == "move"]
                            records.append(as_original(selected, r["label"]))
                        calculate(cells, records).to_csv(
                            stream, header=False, index=False, lineterminator="\n"
                        )
            summaries.append(
                dict(
                    variant=variant,
                    split=split,
                    samples=len(subset),
                    sessions=len({r["session_id"] for r in subset}),
                    known_participants=0,
                    groups=len({r["group_id"] for r in subset}),
                    **{
                        label: sum(r["label"] == label for r in subset)
                        for label in ("human", "moderate_bot", "advanced_bot")
                    },
                    **{
                        p: sum(r["source_phase"] == p for r in subset)
                        for p in ("phase1", "phase2")
                    },
                    feature_csv=int(eligible),
                )
            )
        write_json(
            directory / "metadata.json",
            dict(
                variant=variant,
                feature_csv=eligible,
                samples=len(sample_list),
                unreliable_click_counts=sum(
                    not r["click_counts_reliable"] for r in sample_list
                ),
                selection="moves_only" if variant == CLICK else "ordered_events",
                session_split="../../dataset_metadata/split_manifest.csv",
                summary=[r for r in summaries if r["variant"] == variant],
            ),
        )
    quality = Counter((r["variant"], r["label"], r["reason"]) for r in rejected)
    return (
        summaries,
        rejected,
        [
            {"variant": v, "label": label, "reason": reason, "count": count}
            for (v, label, reason), count in sorted(quality.items())
        ],
    )

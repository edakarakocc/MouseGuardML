"""Plotly views of the prepared, preexisting feature tables."""

import plotly.express as px
import plotly.graph_objects as go

from data import CLASSES, class_title

CLASS_ORDER = [title for title, _ in CLASSES.values()]
COLORS = {title: color for title, color in CLASSES.values()}


def layout(fig, dark, height=325):
    palette = {
        "text": "#d7e2f3" if dark else "#192f4a",
        "grid": "#34465e" if dark else "#e4ebf3",
    }
    fig.update_layout(
        height=height,
        margin=dict(l=58, r=18, t=20, b=42),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=palette["text"]),
        legend=dict(title=None, orientation="h", y=-0.19),
    )
    fig.update_xaxes(
        gridcolor=palette["grid"], zerolinecolor=palette["grid"], automargin=True
    )
    fig.update_yaxes(
        gridcolor=palette["grid"], zerolinecolor=palette["grid"], automargin=True
    )
    return fig


def distribution(frame, dark, *, split=False):
    data = frame.assign(Sınıf=frame["label"].map(class_title))
    if split:
        data = (
            data.groupby(["split", "Sınıf"], observed=True)
            .size()
            .reset_index(name="Oturum")
        )
        fig = px.bar(
            data,
            x="split",
            y="Oturum",
            color="Sınıf",
            barmode="stack",
            color_discrete_map=COLORS,
            category_orders={"Sınıf": CLASS_ORDER, "split": ["Train", "Test"]},
        )
        fig.update_xaxes(title=None)
    else:
        data = data.groupby("Sınıf", observed=True).size().reset_index(name="Oturum")
        fig = px.bar(
            data,
            x="Sınıf",
            y="Oturum",
            color="Sınıf",
            color_discrete_map=COLORS,
            category_orders={"Sınıf": CLASS_ORDER},
        )
        fig.update_layout(showlegend=False)
        fig.update_xaxes(title=None)
    return layout(fig, dark)


def feature_chart(frame, feature, title, dark, *, histogram=False):
    data = frame.assign(Sınıf=frame["label"].map(class_title))
    config = dict(
        color="Sınıf",
        color_discrete_map=COLORS,
        category_orders={"Sınıf": CLASS_ORDER},
        labels={feature: title},
    )
    if histogram:
        fig = px.histogram(data, x=feature, barmode="overlay", opacity=0.65, **config)
        fig.update_yaxes(title="Oturum")
    else:
        fig = px.box(data, x="Sınıf", y=feature, points="outliers", **config)
        fig.update_layout(showlegend=False)
        fig.update_xaxes(title=None)
    return layout(fig, dark, 380)


def correlation(frame, features, dark):
    matrix = frame[list(features)].corr()
    labels = [feature.replace("_", " ") for feature in matrix.columns]
    fig = go.Figure(
        go.Heatmap(
            z=matrix.to_numpy(),
            x=labels,
            y=labels,
            zmin=-1,
            zmax=1,
            colorscale=[[0, "#db704d"], [0.5, "#f1f5f9"], [1, "#2865bb"]],
            hovertemplate="%{y} × %{x}<br>r = %{z:.3f}<extra></extra>",
            colorbar=dict(title="r"),
        )
    )
    fig.update_yaxes(autorange="reversed")
    return layout(fig, dark, 485)

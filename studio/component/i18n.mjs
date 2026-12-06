const english = new Map(Object.entries({
  "Kayıt": "Record",
  "Fare hareketi çalışma alanı": "Mouse movement workspace",
  "MouseGuard yörünge bileşeni": "MouseGuard trajectory player",
  "Segment hızı": "Segment speed",
  "Koordinat · X mavi, Y turuncu": "Coordinates · X blue, Y orange",
  "fare yörüngesi": "mouse trajectory",
  "nokta": "points",
  "nokta/hücre · log renk": "points/cell · log colour",
  "Oynat": "Play",
  "Başa dön": "Restart",
  "Oynatma hızı": "Playback speed",
  "Görünüm": "View",
  "Hız": "Speed",
  "renk aralığı": "colour scale",
  "Tek renk": "Solid",
  "Zaman": "Time",
  "Noktalar": "Points",
  "Yoğunluk": "Density",
  "Tam yörünge": "Full path",
  "Yön": "Direction",
  "Yakınlaştır": "Zoom in",
  "Uzaklaştır": "Zoom out",
  "Görünümü sıfırla": "Reset view",
  "Zaman çizelgesi": "Timeline",
  "Duraklat": "Pause",
  "Devam et": "Resume",
  "Tam ekran incele": "Inspect fullscreen",
  "Geri sar": "Seek backward",
  "İleri sar": "Seek forward",
  "sayı bilinmiyor": "count unknown",
  "pencere": "window",
}));

let language = "tr";
export const setLanguage = value => { language = value === "en" ? "en" : "tr"; };
export const t = value => language === "en" ? (english.get(value) || value) : value;
export const locale = () => language === "en" ? "en-US" : "tr-TR";
export const unit = () => language === "en" ? "cu" : "kb";
export const secondsUnit = () => language === "en" ? "s" : "sn";

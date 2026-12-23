"""
Müşteri Hizmetlerinde Müşteri Temsilcisi ve Yapay Zekâ Destekli Chatbot Tercihi
Proje fonksiyonları (Colab not defteri ve PyTest testleri tarafından kullanılır).

İçerik:
  1. Veri hazırlama ve betimsel özet  (ozet, likert_kontrol, temizle_yatawara, ...)
  2. İstatistiksel testler            (spearman, kruskal, mannwhitney)
  3. Hibrit hizmet modeli             (etkin_karmasiklik, yonlendir, destek_sureci)
"""
import re

import numpy as np
import pandas as pd
from scipy import stats

# ---------------------------------------------------------------------------
# Sabitler
# ---------------------------------------------------------------------------
YATA_GRUPLAR = {
    "CA": [f"CA{i}" for i in range(1, 12)],   # Chatbot özellikleri
    "CE": [f"CE{i}" for i in range(1, 6)],    # Etkileşime bağlılık
    "CT": [f"CT{i}" for i in range(1, 6)],    # Chatbota güven
    "CS": [f"CS{i}" for i in range(1, 7)],    # Chatbot memnuniyeti
    "PI": [f"PI{i}" for i in range(1, 7)],    # Satın alma niyeti
}
T_SORULARI = [f"T{i}" for i in range(1, 8)]

YAS_SUTUNU = "What is your age?"
CINSIYET_SUTUNU = "What is your gender?"
ETKILESIM_SUTUNU = "Have you ever interacted with an AI-driven chatbot while shopping online?"
ISTIHDAM_SUTUNU = "What is your current employment status?"
SIKLIK_SUTUNU = "How often do you shop online?"

# Alışveriş sıklığı sırası (küçük harfle). Listede olmayan kategoriler sıralı analizden çıkarılır.
SIKLIK_SIRASI = {"never": 0, "rarely": 1, "a few times a year": 2,
                 "monthly": 3, "weekly": 4, "daily": 5}

# Hibrit model: sorun türüne göre en düşük karmaşıklık düzeyi (1–5)
SORUN_TABAN = {
    "kargo takibi": 1,
    "sifre sifirlama": 1,
    "siparis durumu": 1,
    "bakiye sorgulama": 1,
    "iade": 3,
    "sikayet": 4,
    "fatura itirazi": 4,
    "teknik sorun": 4,
}
TEMSILCI_ESIGI = 4   # etkin karmaşıklık >= 4 ise doğrudan temsilci

_TR = str.maketrans({"ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
                     "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c",
                     "â": "a", "Â": "a", "î": "i", "û": "u"})


# ---------------------------------------------------------------------------
# 1. Veri hazırlama ve betimsel özet
# ---------------------------------------------------------------------------
def likert_kontrol(df, sutunlar):
    """Seçili sütunlardaki dolu değerlerin 1–5 aralığında olduğunu doğrular."""
    d = df[sutunlar].apply(pd.to_numeric, errors="coerce").stack()
    if len(d) and (d.min() < 1 or d.max() > 5):
        raise ValueError(f"Likert değeri 1–5 dışında: min={d.min()}, max={d.max()}")
    return True


def ozet(df, gruplar):
    """Her grup için yanıt sayısı, toplam puan ve ortalama (eksik değerler sayılmaz)."""
    satirlar = []
    for ad, sutunlar in gruplar.items():
        d = df[sutunlar].apply(pd.to_numeric, errors="coerce").stack()
        satirlar.append({"Değişken": ad, "Yanıt sayısı": int(d.count()),
                         "Toplam puan": int(d.sum()), "Ortalama (1–5)": round(d.mean(), 2)})
    return pd.DataFrame(satirlar)


def temizle_yatawara(df):
    """Sütun adlarını ve metin değerlerini temizler; 'Yes'/'yes'/' YES ' gibi farkları birleştirir."""
    d = df.copy()
    d.columns = [str(c).strip() for c in d.columns]
    for s in (CINSIYET_SUTUNU, ETKILESIM_SUTUNU, ISTIHDAM_SUTUNU, SIKLIK_SUTUNU, YAS_SUTUNU):
        if s in d.columns:
            d[s] = d[s].astype("string").str.strip()
    if ETKILESIM_SUTUNU in d.columns:
        d[ETKILESIM_SUTUNU] = d[ETKILESIM_SUTUNU].str.capitalize()
    return d


def kisi_ortalamasi(df, sutunlar):
    """Her katılımcı için seçili maddelerin ortalaması (bir satır = bir kişi)."""
    return df[sutunlar].apply(pd.to_numeric, errors="coerce").mean(axis=1)


def _ilk_sayi(metin):
    m = re.search(r"\d+", str(metin))
    return float(m.group()) if m else np.nan


def yata_degiskenleri(df):
    """Yatawara verisinden kişi bazlı ölçek ortalamaları ve gruplama değişkenlerini üretir."""
    k = pd.DataFrame(index=df.index)
    for ad, sutunlar in YATA_GRUPLAR.items():
        k[ad] = kisi_ortalamasi(df, sutunlar)
    k["Yas"] = df[YAS_SUTUNU]
    k["Yas_alt"] = df[YAS_SUTUNU].map(_ilk_sayi).astype(float)
    k["Cinsiyet"] = df[CINSIYET_SUTUNU]
    k["Istihdam"] = df[ISTIHDAM_SUTUNU]
    k["Siklik"] = df[SIKLIK_SUTUNU]
    k["Siklik_sira"] = (df[SIKLIK_SUTUNU].astype("string").str.strip().str.lower()
                        .map(SIKLIK_SIRASI).astype(float))
    k["Etkilesim"] = df[ETKILESIM_SUTUNU]
    return k


def rama_yas_grubu(deger):
    """Ramadhani yaş grubunu birleştirir: 13–28, 29–44, 45+ (61–79 grubunda yalnızca 2 kişi var)."""
    a = _ilk_sayi(deger)
    if np.isnan(a):
        return np.nan
    if a <= 28:
        return "13–28"
    if a <= 44:
        return "29–44"
    return "45+"


def rama_degiskenleri(df):
    """Ramadhani verisinden kişi bazlı T1–T7 ortalaması ve birleştirilmiş yaş grubu."""
    k = pd.DataFrame(index=df.index)
    k["T_ort"] = kisi_ortalamasi(df, T_SORULARI)
    k["Yas"] = df["Age"].map(rama_yas_grubu)
    k["Cinsiyet"] = df["Gender"]
    return k


# ---------------------------------------------------------------------------
# 2. İstatistiksel testler
# ---------------------------------------------------------------------------
def spearman(x, y):
    """Spearman sıra korelasyonu. Dönüş: {'rho', 'p', 'n'}."""
    d = pd.concat([pd.Series(x).reset_index(drop=True),
                   pd.Series(y).reset_index(drop=True)], axis=1).dropna()
    if len(d) < 3:
        raise ValueError("Korelasyon için en az 3 geçerli gözlem gerekir.")
    if d.iloc[:, 0].nunique() < 2 or d.iloc[:, 1].nunique() < 2:
        raise ValueError("Değişkenlerden biri sabit; korelasyon hesaplanamaz.")
    rho, p = stats.spearmanr(d.iloc[:, 0], d.iloc[:, 1])
    return {"rho": float(rho), "p": float(p), "n": int(len(d))}


def kruskal(df, deger, grup, min_n=5):
    """Gruplar arası Kruskal-Wallis testi (n < min_n olan gruplar dışarıda bırakılır).
    Dönüş: H, p, n, k, eps2 (etki büyüklüğü) ve grup tablosu."""
    d = df[[deger, grup]].dropna()
    gruplar = {g: v[deger].to_numpy(dtype=float) for g, v in d.groupby(grup, observed=True)
               if len(v) >= min_n}
    if len(gruplar) < 2:
        raise ValueError("Karşılaştırma için en az iki yeterli büyüklükte grup gerekir.")
    h, p = stats.kruskal(*gruplar.values())
    n = sum(len(v) for v in gruplar.values())
    tablo = pd.DataFrame({"Grup": list(gruplar),
                          "n": [len(v) for v in gruplar.values()],
                          "Ortalama": [round(float(np.mean(v)), 2) for v in gruplar.values()],
                          "Ortanca": [round(float(np.median(v)), 2) for v in gruplar.values()]})
    return {"H": float(h), "p": float(p), "n": int(n), "k": len(gruplar),
            "eps2": float(h / (n - 1)), "tablo": tablo}


def mannwhitney(df, deger, grup, min_n=5):
    """İki grup için Mann-Whitney U testi. r = sıra-biserial korelasyon."""
    d = df[[deger, grup]].dropna()
    gruplar = {g: v[deger].to_numpy(dtype=float) for g, v in d.groupby(grup, observed=True)
               if len(v) >= min_n}
    if len(gruplar) != 2:
        raise ValueError("Mann-Whitney için tam olarak iki yeterli büyüklükte grup gerekir.")
    (ad_a, a), (ad_b, b) = list(gruplar.items())
    u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
    tablo = pd.DataFrame({"Grup": [ad_a, ad_b], "n": [len(a), len(b)],
                          "Ortalama": [round(float(a.mean()), 2), round(float(b.mean()), 2)]})
    return {"U": float(u), "p": float(p), "r": float(2 * u / (len(a) * len(b)) - 1), "tablo": tablo}


def karsilastir_tablo(df, grup, degiskenler, min_n=5):
    """Birden çok değişken için Kruskal-Wallis sonuçlarını tek tabloda toplar."""
    satirlar = []
    for v in degiskenler:
        try:
            s = kruskal(df, v, grup, min_n)
            satirlar.append({"Değişken": v, "Grup sayısı": s["k"], "n": s["n"],
                             "H": round(s["H"], 2), "p": round(s["p"], 4), "ε²": round(s["eps2"], 3)})
        except ValueError:
            satirlar.append({"Değişken": v, "Grup sayısı": 0, "n": 0,
                             "H": np.nan, "p": np.nan, "ε²": np.nan})
    return pd.DataFrame(satirlar)


def hipotez_karari(p, rho, beklenen="+", alpha=0.05):
    """Korelasyon sonucunu hipotezin beklenen yönüyle karşılaştırır ('+' veya '-')."""
    if p is None or np.isnan(p) or p >= alpha:
        return "Desteklenmedi (anlamlı ilişki bulunamadı)"
    yon = "+" if rho > 0 else "-"
    return "Desteklendi" if yon == beklenen else "Desteklenmedi (anlamlı ama ters yönde)"


def p_metni(p):
    return "p < 0,001" if p < 0.001 else f"p = {p:.3f}".replace(".", ",")


# ---------------------------------------------------------------------------
# 3. Hibrit hizmet modeli
# UML karşılığı (Class diyagramı): HibritYonlendirici.etkinKarmasiklik() -> etkin_karmasiklik(),
#   HibritYonlendirici.yonlendir() -> yonlendir(), HibritYonlendirici.destekSureci() -> destek_sureci(),
#   Chatbot.temsilciyeAktar() -> destek_sureci() içindeki aktarma adımı,
#   DestekTalebi.sorunTuru / karmasiklikDuzeyi / duygusal -> fonksiyon parametreleri.
# Activity diyagramı: "Etkin karmaşıklık hesaplanır" -> etkin_karmasiklik();
#   "Duygusal mı veya etkin karmaşıklık >= 4?" -> yonlendir(); "Sorun çözüldü mü?" -> destek_sureci().
# ---------------------------------------------------------------------------
def _normalize(metin):
    return str(metin).translate(_TR).strip().lower()


def etkin_karmasiklik(sorun_turu, karmasiklik):
    """Etkin karmaşıklık = max(verilen düzey, sorun türünün taban düzeyi).

    UML: HibritYonlendirici.etkinKarmasiklik(). Bilinmeyen sorun türlerinde taban düzey 1 alınır.
    """
    if not isinstance(sorun_turu, str) or not sorun_turu.strip():
        raise ValueError("sorun_turu boş olamaz.")
    if isinstance(karmasiklik, bool) or not isinstance(karmasiklik, (int, np.integer)):
        raise ValueError("karmasiklik 1–5 arasında bir tam sayı olmalıdır.")
    if not 1 <= karmasiklik <= 5:
        raise ValueError("karmasiklik 1–5 arasında olmalıdır.")
    return max(int(karmasiklik), SORUN_TABAN.get(_normalize(sorun_turu), 1))


def yonlendir(sorun_turu, karmasiklik, duygusal=False):
    """Talebin ilk destek kanalını belirler: 'chatbot' veya 'temsilci'.

    UML: HibritYonlendirici.yonlendir(). Kullanıcı kanal seçmez; kanalı bu kurallar belirler
    (Aweda-Akinuliola ve Odunewu, 2026; Decelis ve Castillo, 2025'in önerilerine dayanır):
      - Duygusal açıdan hassas talep               -> temsilci
      - Etkin karmaşıklık >= 4                     -> temsilci
      - Aksi halde                                 -> chatbot (çözemezse temsilciye aktarılır)
    """
    etkin = etkin_karmasiklik(sorun_turu, karmasiklik)
    if not isinstance(duygusal, (bool, np.bool_)):
        raise ValueError("duygusal True veya False olmalıdır.")
    if duygusal or etkin >= TEMSILCI_ESIGI:
        return "temsilci"
    return "chatbot"


def destek_sureci(sorun_turu, karmasiklik, duygusal=False, chatbot_cozdu=None):
    """Aktivite diyagramındaki süreci çalıştırır (UML: HibritYonlendirici.destekSureci()).

    chatbot_cozdu: ilk kanal chatbot ise chatbotun sorunu çözüp çözmediği (True/False).
    Dönüş: ilk_destek, aktarildi, son_destek ve adım listesi.
    """
    ilk = yonlendir(sorun_turu, karmasiklik, duygusal)
    adimlar = ["Müşteri sorununu bildirdi", f"Hibrit model ilk kanalı seçti: {ilk}"]

    if ilk == "temsilci":
        adimlar += ["Temsilci yanıt verdi", "Müşteri memnuniyeti değerlendirdi"]
        return {"ilk_destek": ilk, "aktarildi": False, "son_destek": "temsilci", "adimlar": adimlar}

    if not isinstance(chatbot_cozdu, (bool, np.bool_)):
        raise ValueError("Chatbot yolunda chatbot_cozdu True veya False verilmelidir.")
    adimlar.append("Chatbot yanıt verdi")
    if chatbot_cozdu:
        adimlar.append("Müşteri memnuniyeti değerlendirdi")
        return {"ilk_destek": ilk, "aktarildi": False, "son_destek": "chatbot", "adimlar": adimlar}

    adimlar += ["Talep temsilciye aktarıldı", "Temsilci yanıt verdi", "Müşteri memnuniyeti değerlendirdi"]
    return {"ilk_destek": ilk, "aktarildi": True, "son_destek": "temsilci", "adimlar": adimlar}

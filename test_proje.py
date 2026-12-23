"""
PyTest testleri - proje.py
Test türleri: birim (B), entegrasyon (E), sistem (S); kara kutu (KK) ve beyaz kutu (BK).
Çalıştırma:  python -m pytest -v test_proje.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import proje

SONUC = Path("sonuc")


# ---------------------------------------------------------------------------
# Yardımcı: Yatawara ve Ramadhani ile aynı sütun yapısına sahip SAHTE test verisi
# (yalnızca kodu denemek için; araştırma sonucu değildir)
# ---------------------------------------------------------------------------
def sahte_yata(n=150, seed=0):
    rng = np.random.default_rng(seed)
    d = {}
    for sutunlar in proje.YATA_GRUPLAR.values():
        for s in sutunlar:
            d[s] = rng.integers(1, 6, n)
    d[proje.YAS_SUTUNU] = rng.choice(["18-29 years", "30-39 years", "40-49 years"], n)
    d[proje.CINSIYET_SUTUNU] = rng.choice(["Male", "Female"], n)
    d[proje.ETKILESIM_SUTUNU] = rng.choice(["Yes", "yes", " YES ", "No"], n)
    d[proje.ISTIHDAM_SUTUNU] = rng.choice(["Student", "Employed full-time"], n)
    d[proje.SIKLIK_SUTUNU] = rng.choice(["Daily", "Monthly", "A few times a year"], n)
    return pd.DataFrame(d)


def sahte_rama(n=120, seed=1):
    rng = np.random.default_rng(seed)
    d = {t: rng.integers(1, 6, n) for t in proje.T_SORULARI}
    d["Age"] = rng.choice(["13 - 28 years (Generation Z)", "29 - 44 years (Millennials)",
                           "45 - 60 years (Generation X)", "61 - 79 years (Baby Boomers)"], n)
    d["Gender"] = rng.choice(["Male", "Female"], n)
    return pd.DataFrame(d)


# ===========================================================================
# BİRİM TESTLERİ - veri hazırlama (beyaz kutu: fonksiyonun iç mantığı bilinerek yazıldı)
# ===========================================================================
def test_ozet_toplam_ve_ortalama():
    df = pd.DataFrame({"A": [1, 2, 3], "B": [4, 5, 5]})
    t = proje.ozet(df, {"G": ["A", "B"]})
    assert t.loc[0, "Yanıt sayısı"] == 6
    assert t.loc[0, "Toplam puan"] == 20
    assert t.loc[0, "Ortalama (1–5)"] == 3.33


def test_ozet_eksik_deger_sayilmaz():
    df = pd.DataFrame({"A": [5, np.nan, 3], "B": [4, 4, np.nan]})
    t = proje.ozet(df, {"G": ["A", "B"]})
    assert t.loc[0, "Yanıt sayısı"] == 4
    assert t.loc[0, "Toplam puan"] == 16


def test_likert_gecerli_degerler():
    assert proje.likert_kontrol(pd.DataFrame({"A": [1, 3, 5]}), ["A"]) is True


@pytest.mark.parametrize("hatali", [0, 6, -1])
def test_likert_aralik_disi_hata(hatali):
    with pytest.raises(ValueError):
        proje.likert_kontrol(pd.DataFrame({"A": [1, hatali]}), ["A"])


def test_temizle_yes_varyantlari_birlesir():
    d = proje.temizle_yatawara(sahte_yata())
    assert set(d[proje.ETKILESIM_SUTUNU].dropna().unique()) == {"Yes", "No"}


def test_kisi_ortalamasi():
    df = pd.DataFrame({"A": [1, 5], "B": [3, 5], "C": [5, np.nan]})
    assert proje.kisi_ortalamasi(df, ["A", "B", "C"]).tolist() == [3.0, 5.0]


def test_rama_yas_grubu_birlestirme():
    assert proje.rama_yas_grubu("13 - 28 years (Generation Z)") == "13–28"
    assert proje.rama_yas_grubu("29 - 44 years (Millennials)") == "29–44"
    assert proje.rama_yas_grubu("61 - 79 years (Baby Boomers)") == "45+"


# ===========================================================================
# BİRİM TESTLERİ - istatistik
# ===========================================================================
def test_spearman_tam_pozitif_iliski():
    s = proje.spearman([1, 2, 3, 4, 5], [10, 20, 30, 40, 50])
    assert s["rho"] == pytest.approx(1.0) and s["n"] == 5


def test_spearman_tam_negatif_iliski():
    assert proje.spearman([1, 2, 3, 4, 5], [5, 4, 3, 2, 1])["rho"] == pytest.approx(-1.0)


def test_spearman_sabit_girdi_hata():
    with pytest.raises(ValueError):
        proje.spearman([3, 3, 3, 3], [1, 2, 3, 4])


def test_spearman_az_gozlem_hata():
    with pytest.raises(ValueError):
        proje.spearman([1, 2], [1, 2])


def test_kruskal_belirgin_fark_anlamli():
    df = pd.DataFrame({"y": [1, 1, 2, 1, 2, 5, 5, 4, 5, 4], "g": list("aaaaabbbbb")})
    s = proje.kruskal(df, "y", "g", min_n=5)
    assert s["p"] < 0.05 and s["k"] == 2 and s["n"] == 10


def test_kruskal_tek_grup_hata():
    df = pd.DataFrame({"y": [1, 2, 3, 4, 5, 1], "g": ["a"] * 6})
    with pytest.raises(ValueError):
        proje.kruskal(df, "y", "g")


def test_mannwhitney_iki_grup():
    df = pd.DataFrame({"y": [1, 2, 1, 2, 1, 5, 4, 5, 4, 5], "g": list("aaaaabbbbb")})
    s = proje.mannwhitney(df, "y", "g")
    assert s["p"] < 0.05 and len(s["tablo"]) == 2


def test_hipotez_karari_yonler():
    assert proje.hipotez_karari(0.01, 0.4, "+") == "Desteklendi"
    assert proje.hipotez_karari(0.01, -0.4, "+").startswith("Desteklenmedi (anlamlı ama ters")
    assert proje.hipotez_karari(0.30, 0.4, "+").startswith("Desteklenmedi (anlamlı ilişki")


# ===========================================================================
# HİBRİT MODEL - kara kutu test senaryoları (girdi -> beklenen çıktı)
# ===========================================================================
@pytest.mark.parametrize("tur, karmasiklik, duygusal, beklenen", [
    ("kargo takibi", 1, False, "chatbot"),       # S1: basit ve rutin
    ("Şifre sıfırlama", 2, False, "chatbot"),    # S2: Türkçe karakter ve büyük harf
    ("şikâyet", 2, False, "temsilci"),           # S3: tür tabanı (4) devreye girer
    ("kargo takibi", 1, True, "temsilci"),       # S4: duygusal açıdan hassas
    ("fatura itirazı", 1, False, "temsilci"),    # S5: karmaşık tür
    ("iade", 3, False, "chatbot"),               # S6: orta düzey; çözemezse aktarılır
    ("bilinmeyen tür", 5, False, "temsilci"),    # S7: bilinmeyen tür, yüksek karmaşıklık
])
def test_yonlendir_senaryolari(tur, karmasiklik, duygusal, beklenen):
    assert proje.yonlendir(tur, karmasiklik, duygusal) == beklenen


@pytest.mark.parametrize("tur, karmasiklik, duygusal", [
    ("kargo takibi", 0, False),
    ("kargo takibi", 6, False),
    ("kargo takibi", "3", False),
    ("kargo takibi", True, False),
    ("", 2, False),
    (None, 2, False),
    ("kargo takibi", 2, "evet"),
])
def test_yonlendir_gecersiz_girdi(tur, karmasiklik, duygusal):
    with pytest.raises(ValueError):
        proje.yonlendir(tur, karmasiklik, duygusal)


@pytest.mark.parametrize("tur, karmasiklik, beklenen", [
    ("kargo takibi", 1, 1),      # taban 1, verilen 1
    ("kargo takibi", 3, 3),      # verilen düzey tabandan büyük: verilen korunur
    ("şikâyet", 2, 4),           # taban 4, verilen 2: taban devreye girer
    ("iade", 2, 3),              # taban 3
    ("bilinmeyen tür", 2, 2),    # bilinmeyen tür: taban 1, verilen korunur
])
def test_etkin_karmasiklik(tur, karmasiklik, beklenen):
    assert proje.etkin_karmasiklik(tur, karmasiklik) == beklenen


@pytest.mark.parametrize("tur, karmasiklik", [("", 2), (None, 2), ("iade", 0), ("iade", 6), ("iade", "3")])
def test_etkin_karmasiklik_gecersiz_girdi(tur, karmasiklik):
    with pytest.raises(ValueError):
        proje.etkin_karmasiklik(tur, karmasiklik)


def test_surec_chatbot_cozdu():
    s = proje.destek_sureci("kargo takibi", 1, False, chatbot_cozdu=True)
    assert (s["ilk_destek"], s["aktarildi"], s["son_destek"]) == ("chatbot", False, "chatbot")


def test_surec_chatbot_cozemedi_aktarilir():
    s = proje.destek_sureci("kargo takibi", 1, False, chatbot_cozdu=False)
    assert (s["ilk_destek"], s["aktarildi"], s["son_destek"]) == ("chatbot", True, "temsilci")
    assert "Talep temsilciye aktarıldı" in s["adimlar"]


def test_surec_dogrudan_temsilci_aktarma_yok():
    s = proje.destek_sureci("sikayet", 3, False)
    assert (s["ilk_destek"], s["aktarildi"], s["son_destek"]) == ("temsilci", False, "temsilci")


def test_surec_chatbot_yolunda_sonuc_zorunlu():
    with pytest.raises(ValueError):
        proje.destek_sureci("kargo takibi", 1, False)


# ===========================================================================
# ENTEGRASYON TESTLERİ - veri hazırlama + istatistik birlikte
# ===========================================================================
def test_entegrasyon_yatawara_analiz_hatti():
    d = proje.temizle_yatawara(sahte_yata())
    k = proje.yata_degiskenleri(d)
    s = proje.spearman(k["CT"], k["CS"])                      # H3 hattı
    assert -1 <= s["rho"] <= 1 and 0 <= s["p"] <= 1 and s["n"] == len(k)
    tablo = proje.karsilastir_tablo(k, "Yas", ["CT", "CS", "CE", "PI"])   # H5 hattı
    assert len(tablo) == 4 and tablo["p"].between(0, 1).all()
    assert proje.mannwhitney(k, "CT", "Etkilesim")["p"] <= 1  # H6 hattı


def test_entegrasyon_rama_yas_grubu_ve_ortalama():
    r = proje.rama_degiskenleri(sahte_rama())
    assert set(r["Yas"].unique()) == {"13–28", "29–44", "45+"}
    assert r["T_ort"].between(1, 5).all()
    assert proje.kruskal(r, "T_ort", "Yas")["k"] == 3


# ===========================================================================
# SİSTEM TESTLERİ - not defteri çalıştırıldıktan sonra üretilen çıktı dosyaları
# ===========================================================================
sonuc_yok = pytest.mark.skipif(not SONUC.exists(), reason="Önce not defterini çalıştırın (sonuc/ klasörü yok)")


@sonuc_yok
def test_sistem_ozet_katilimci_sayilari():
    df = pd.read_csv(SONUC / "ozet.csv")
    d = dict(zip(df["metrik"], df["deger"]))
    assert int(d["Yatawara katılımcı sayısı"]) == 385
    assert int(d["Ramadhani katılımcı sayısı"]) == 297


@sonuc_yok
def test_sistem_ortalamalar_1_5_arasinda():
    for dosya in ("Yatawara_Chatbot_Ortalamalari.csv", "Ramadhani_Musteri_Temsilcisi_T1_T7.csv"):
        assert pd.read_csv(SONUC / dosya)["Ortalama (1–5)"].between(1, 5).all()


@sonuc_yok
def test_sistem_grafikler_olusmus():
    for g in ("grafik1_yatawara_yas_cinsiyet.png", "grafik2_ramadhani_yas_cinsiyet.png",
              "grafik3_chatbot.png", "grafik4_musteri_temsilcisi_T1_T7.png", "grafik5_tuik.png"):
        assert (SONUC / g).exists(), g

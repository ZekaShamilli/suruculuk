# -*- coding: utf-8 -*-
import csv
import datetime as dt
import json
import os
import random
import re
import shutil
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, messagebox, filedialog

# Pillow varsa hər formatı (JPG daxil) işləyirik, yoxdursa yalnız PNG/GIF.
try:
    from PIL import Image, ImageTk
    PILLOW_VAR = True
except Exception:
    PILLOW_VAR = False

# --- Cavab açarı -------------------------------------------------------------
DEMO_REJIM = False
try:
    from cavablar import cevap_anahtari
except Exception:  # cavablar.py tapılmadısa proqram bağlanmasın
    DEMO_REJIM = True
    cevap_anahtari = {
        b: [random.randint(1, 5) for _ in range(20)] for b in range(1, 78)
    }

QOVLUQ = os.path.dirname(os.path.abspath(__file__))
DATA_FAYLI = os.path.join(QOVLUQ, "imtahan_datasi.json")
CSV_FAYLI = os.path.join(QOVLUQ, "imtahan_loglari.csv")
SEKIL_QOVLUGU = os.path.join(QOVLUQ, "sekiller")
SEKIL_UZANTILAR = (".png", ".gif", ".jpg", ".jpeg", ".jfif", ".bmp", ".webp")
SEKIL_MAX = 1600  # saxlanarkən şəklin maksimum tərəfi
BILET_SAYI = 77
BILET_SUAL_SAYI = 20
IMTAHAN_SUAL = 10        # imtahan rejimində sual sayı
IMTAHAN_SEHV_HEDDI = 2   # bu qədər səhvdə imtahan dayanır
BILET_MIN_SUAL = 5       # zəif/güclü siyahısına düşmək üçün minimum sual

# --- Palitra: yol nişanı dili (qrafit + nişan sarısı + siqnal rəngləri) ------
BG = "#161A20"
CARD = "#20262F"
CARD_2 = "#2A313C"
LINE = "#39424F"
TEXT = "#E8ECF2"
MUTED = "#8B98A9"
SARI = "#F2C14E"     # nişan sarısı — vurğu
YASIL = "#3FA66C"    # doğru
QIRMIZI = "#D64545"  # səhv
MAVI = "#5B8DEF"
TUND = "#101418"

# Fontlar tk kökü yarandıqdan sonra doldurulur (bax: fontlari_qur).
F_BODY = F_BODY_B = F_SMALL = F_SMALL_B = F_H1 = F_H2 = F_MONO = F_PLATE = None


def fontlari_qur():
    """Sistemdə mövcud olan ən yaxşı şrifti seçir (Windows/macOS/Linux)."""
    global F_BODY, F_BODY_B, F_SMALL, F_SMALL_B, F_H1, F_H2, F_MONO, F_PLATE
    mevcud = set(tkfont.families())

    def sec(namizedler, yedek):
        for ad in namizedler:
            if ad in mevcud:
                return ad
        return yedek

    g = sec(["Segoe UI", "SF Pro Text", "Helvetica Neue", "Ubuntu", "DejaVu Sans"],
            "TkDefaultFont")
    m = sec(["Consolas", "SF Mono", "Menlo", "Ubuntu Mono", "DejaVu Sans Mono"],
            "TkFixedFont")

    F_BODY = (g, 11)
    F_BODY_B = (g, 11, "bold")
    F_SMALL = (g, 9)
    F_SMALL_B = (g, 8, "bold")
    F_H1 = (g, 20, "bold")
    F_H2 = (g, 14, "bold")
    F_MONO = (m, 13)
    F_PLATE = (m, 34, "bold")


# =============================================================================
#  MƏNTİQ QATI  (main.py ilə eyni çəki alqoritmi)
# =============================================================================
def bos_log():
    return {
        "baxis": 0,
        "duz": 0,
        "sehv": 0,
        "verilen_cavablar": [],
        "ardicil_duz": 0,
        "ardicil_sehv": 0,
    }


def bos_baza():
    baza = {"loglar": {}, "cekiler": {}, "sessiyalar": [], "nisanlar": [],
            "gunler": {}, "ayarlar": {}}
    for bilet in range(1, BILET_SAYI + 1):
        for sual in range(1, BILET_SUAL_SAYI + 1):
            acar = f"{bilet}-{sual}"
            baza["loglar"][acar] = bos_log()
            baza["cekiler"][acar] = 1.0
    baza["ayarlar"] = {"gunluk_hedef": 40, "avto_kecid": False}
    return baza


def datalari_yukle():
    baza = {}
    if os.path.exists(DATA_FAYLI):
        try:
            with open(DATA_FAYLI, "r", encoding="utf-8") as f:
                baza = json.load(f)
        except (json.JSONDecodeError, OSError):
            baza = {}

    baza.setdefault("loglar", {})
    baza.setdefault("cekiler", {})
    baza.setdefault("sessiyalar", [])
    baza.setdefault("nisanlar", [])
    baza.setdefault("gunler", {})
    baza.setdefault("ayarlar", {})
    baza["ayarlar"].setdefault("gunluk_hedef", 40)
    baza["ayarlar"].setdefault("avto_kecid", False)

    for bilet in range(1, BILET_SAYI + 1):
        for sual in range(1, BILET_SUAL_SAYI + 1):
            acar = f"{bilet}-{sual}"
            baza["loglar"].setdefault(acar, bos_log())
            baza["cekiler"].setdefault(acar, 1.0)
    return baza


def datalari_yadda_saxla(baza):
    try:
        with open(DATA_FAYLI, "w", encoding="utf-8") as f:
            json.dump(baza, f, ensure_ascii=False, indent=4)
        return True
    except OSError:
        return False


def suali_qiymetlendir(baza, acar, cavab, duzgun_cavab):
    """Cavabı yoxlayır, statistikanı və çəkini yeniləyir."""
    log = baza["loglar"][acar]
    log["baxis"] += 1
    log["verilen_cavablar"].append(cavab)

    if cavab == duzgun_cavab:
        log["duz"] += 1
        log["ardicil_duz"] += 1
        if log["ardicil_sehv"] > 0:
            baza["cekiler"][acar] = 1.20
            log["ardicil_sehv"] = 0
        elif log["ardicil_duz"] == 2 and baza["cekiler"][acar] == 1.20:
            baza["cekiler"][acar] = 0.90
        elif log["ardicil_duz"] >= 3:
            baza["cekiler"][acar] = max(0.2, baza["cekiler"][acar] * 0.70)
        return True

    log["sehv"] += 1
    log["ardicil_sehv"] += 1
    log["ardicil_duz"] = 0
    if log["ardicil_sehv"] == 1:
        baza["cekiler"][acar] *= 1.15
    elif log["ardicil_sehv"] == 2:
        baza["cekiler"][acar] *= 1.25
    else:
        baza["cekiler"][acar] *= 1.35
    baza["cekiler"][acar] = min(baza["cekiler"][acar], 25.0)
    return False


def agilli_test_yarat(baza, sual_sayi=10):
    """Çəkiyə görə təkrarsız seçim (zəif suallar daha tez düşür)."""
    havuz = list(baza["cekiler"].keys())
    cekiler = [baza["cekiler"][a] for a in havuz]
    secilmis = []
    for _ in range(min(sual_sayi, len(havuz))):
        secim = random.choices(range(len(havuz)), weights=cekiler, k=1)[0]
        secilmis.append(havuz.pop(secim))
        cekiler.pop(secim)
    random.shuffle(secilmis)
    return secilmis


def acarlari_sec(baza, rejim, say):
    """Test rejiminə görə sual açarlarını qaytarır."""
    loglar = baza["loglar"]
    if rejim == "agilli":
        return agilli_test_yarat(baza, say)

    if rejim == "sehvler":
        havuz = [a for a, i in loglar.items() if i["sehv"] > 0]
        havuz.sort(key=lambda a: baza["cekiler"].get(a, 1.0), reverse=True)
        havuz = havuz[:max(say * 3, say)]
    elif rejim == "islenmemis":
        havuz = [a for a, i in loglar.items() if i["baxis"] == 0]
    elif rejim == "nisanlar":
        havuz = [a for a in baza["nisanlar"] if a in loglar]
    else:  # tesadufi
        havuz = list(loglar.keys())

    random.shuffle(havuz)
    return havuz[:say]


def umumi_statistika(baza):
    """duz/sehv — bütün cavabların cəmi; son_* — hər sualın yalnız son cavabı."""
    islenmis = duz = sehv = son_duz = son_sehv = 0
    for acar, info in baza["loglar"].items():
        if info["baxis"] > 0:
            islenmis += 1
        duz += info["duz"]
        sehv += info["sehv"]
        son = son_cavab_duzdur(acar, info)
        if son is True:
            son_duz += 1
        elif son is False:
            son_sehv += 1
    cem = duz + sehv
    son_cem = son_duz + son_sehv
    return {
        "islenmis": islenmis,
        "islenmemis": len(baza["loglar"]) - islenmis,
        "duz": duz,
        "sehv": sehv,
        "faiz": (duz / cem * 100) if cem else 0.0,
        "son_duz": son_duz,
        "son_sehv": son_sehv,
        "son_faiz": (son_duz / son_cem * 100) if son_cem else 0.0,
    }


def son_cavab_duzdur(acar, info):
    """Bu suala verilən ƏN SON cavab düzgün idimi? Heç cavab yoxdursa None."""
    if not info.get("verilen_cavablar"):
        return None
    try:
        bilet, sual = map(int, acar.split("-"))
        duzgun = cevap_anahtari[bilet][sual - 1]
    except (ValueError, KeyError, IndexError):
        return None
    return info["verilen_cavablar"][-1] == duzgun


def bilet_statistikasi(baza):
    """Hər bilet üçün: neçə sual işlənib və onların neçəsi hazırda düz bilinir.

    Faiz cavab tarixçəsinin cəmi ilə deyil, hər sualın son cavabı ilə hesablanır:
    bir sualı əvvəl səhv, sonra düz işləmisinizsə, o sual "düz" sayılır.
    """
    netice = {b: {"islenmis": 0, "duz": 0, "sehv": 0, "cavab": 0}
              for b in range(1, BILET_SAYI + 1)}
    for acar, info in baza["loglar"].items():
        bilet = int(acar.split("-")[0])
        if bilet not in netice:
            continue
        netice[bilet]["cavab"] += info["duz"] + info["sehv"]
        son = son_cavab_duzdur(acar, info)
        if son is None:
            continue
        netice[bilet]["islenmis"] += 1
        if son:
            netice[bilet]["duz"] += 1
        else:
            netice[bilet]["sehv"] += 1
    for d in netice.values():
        d["faiz"] = (d["duz"] / d["islenmis"] * 100) if d["islenmis"] else 0.0
    return netice


def bugun():
    return dt.date.today().isoformat()


def gun_qeyd(baza, duzdur):
    gun = baza["gunler"].setdefault(bugun(), {"cavab": 0, "duz": 0})
    gun["cavab"] += 1
    if duzdur:
        gun["duz"] += 1


def seriya_hesabla(baza):
    """Ardıcıl neçə gün məşq edilib."""
    gunler = baza["gunler"]
    tarix = dt.date.today()
    if tarix.isoformat() not in gunler:
        tarix -= dt.timedelta(days=1)
    say = 0
    while tarix.isoformat() in gunler and gunler[tarix.isoformat()]["cavab"] > 0:
        say += 1
        tarix -= dt.timedelta(days=1)
    return say


def sessiya_yaz(baza, ad, duz, sehv, saniye):
    baza["sessiyalar"].append({
        "tarix": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "rejim": ad,
        "duz": duz,
        "sehv": sehv,
        "saniye": int(saniye),
    })
    baza["sessiyalar"] = baza["sessiyalar"][-300:]


def vaxt_formati(saniye):
    saniye = int(saniye)
    return f"{saniye // 60:02d}:{saniye % 60:02d}"


# =============================================================================
#  ŞƏKİL QATI  — hər sualın şəkli sekiller/ qovluğunda "bilet-sual.png" adı ilə
# =============================================================================
def sekil_yolu(acar):
    """Bu sualın şəkli varsa yolunu qaytarır."""
    for uzanti in SEKIL_UZANTILAR:
        yol = os.path.join(SEKIL_QOVLUGU, acar + uzanti)
        if os.path.exists(yol):
            return yol
    return None


def sekilli_suallar():
    """Şəkli olan sual açarlarının çoxluğu."""
    netice = set()
    if not os.path.isdir(SEKIL_QOVLUGU):
        return netice
    for ad in os.listdir(SEKIL_QOVLUGU):
        kok, uzanti = os.path.splitext(ad)
        if uzanti.lower() in SEKIL_UZANTILAR and "-" in kok:
            netice.add(kok)
    return netice


def sekil_sil(acar):
    yol = sekil_yolu(acar)
    if yol:
        try:
            os.remove(yol)
            return True
        except OSError:
            return False
    return False


def sekil_elave(acar, menbe):
    """Faylı sekiller/ qovluğuna köçürür. (uğur, mesaj) qaytarır."""
    try:
        os.makedirs(SEKIL_QOVLUGU, exist_ok=True)
    except OSError:
        return False, "sekiller qovluğu yaradıla bilmədi"

    uzanti = os.path.splitext(menbe)[1].lower()
    if uzanti not in SEKIL_UZANTILAR:
        return False, "dəstəklənməyən format"

    sekil_sil(acar)
    try:
        if PILLOW_VAR:
            with Image.open(menbe) as im:
                im = im.convert("RGB")
                im.thumbnail((SEKIL_MAX, SEKIL_MAX))
                im.save(os.path.join(SEKIL_QOVLUGU, acar + ".png"), "PNG")
        else:
            if uzanti not in (".png", ".gif"):
                return False, "Pillow qurulmayıb — yalnız PNG və GIF"
            shutil.copy(menbe, os.path.join(SEKIL_QOVLUGU, acar + uzanti))
    except Exception:
        return False, "fayl oxuna bilmədi"
    return True, "əlavə olundu"


def addan_acar(fayl_adi):
    """'12-4.jpg', 'bilet12_sual4.png' kimi adlardan bilet-sual açarı çıxarır."""
    reqemler = re.findall(r"\d+", os.path.splitext(os.path.basename(fayl_adi))[0])
    if len(reqemler) < 2:
        return None
    bilet, sual = int(reqemler[0]), int(reqemler[1])
    if 1 <= bilet <= BILET_SAYI and 1 <= sual <= BILET_SUAL_SAYI:
        return f"{bilet}-{sual}"
    return None


def sekil_yukle(yol, max_en, max_boy):
    """Şəkli verilmiş ölçüyə sığdırıb Tkinter obyektinə çevirir."""
    max_en, max_boy = max(60, int(max_en)), max(60, int(max_boy))
    try:
        if PILLOW_VAR:
            with Image.open(yol) as im:
                im = im.convert("RGB")
                im.thumbnail((max_en, max_boy))
                return ImageTk.PhotoImage(im)
        sekil = tk.PhotoImage(file=yol)
        bolen = max(1, -(-sekil.width() // max_en), -(-sekil.height() // max_boy))
        return sekil.subsample(bolen) if bolen > 1 else sekil
    except Exception:
        return None


# =============================================================================
#  KÖMƏKÇİ VİDCETLƏR
# =============================================================================
class Dugme(tk.Frame):
    """tk.Button-un platformadan asılı rəng problemi olmadan düymə."""

    def __init__(self, master, metin, komanda, ton="esas", eni=None, **kw):
        tonlar = {
            "esas": (SARI, TUND, "#FFD46B"),
            "ikinci": (CARD_2, TEXT, LINE),
            "yasil": (YASIL, "#0E1A13", "#4CBF7E"),
            "qirmizi": (QIRMIZI, "#1A0E0E", "#E85C5C"),
        }
        self.fon, self.yazi, self.hover = tonlar[ton]
        super().__init__(master, bg=self.fon, cursor="hand2",
                         highlightthickness=0, **kw)
        self.komanda = komanda
        self.aktiv = True
        self.label = tk.Label(self, text=metin, bg=self.fon, fg=self.yazi,
                              font=F_BODY_B, padx=18, pady=10)
        if eni:
            self.label.config(width=eni)
        self.label.pack(fill="both", expand=True)
        for w in (self, self.label):
            w.bind("<Button-1>", self._klik)
            w.bind("<Enter>", self._gir)
            w.bind("<Leave>", self._cix)

    def _klik(self, _=None):
        if self.aktiv and self.komanda:
            self.komanda()

    def _gir(self, _=None):
        if self.aktiv:
            self.config(bg=self.hover)
            self.label.config(bg=self.hover)

    def _cix(self, _=None):
        if self.aktiv:
            self.config(bg=self.fon)
            self.label.config(bg=self.fon)

    def sondur(self):
        self.aktiv = False
        self.config(bg=CARD_2, cursor="arrow")
        self.label.config(bg=CARD_2, fg=MUTED)


class CavabDugmesi(tk.Frame):
    """1–5 variant düymələri."""

    def __init__(self, master, reqem, komanda):
        super().__init__(master, bg=CARD_2, cursor="hand2", highlightthickness=0)
        self.reqem = reqem
        self.komanda = komanda
        self.aktiv = True
        self.label = tk.Label(self, text=str(reqem), bg=CARD_2, fg=TEXT,
                              font=(F_MONO[0], 26, "bold"), width=3, pady=14)
        self.label.pack(fill="both", expand=True)
        for w in (self, self.label):
            w.bind("<Button-1>", lambda e: self._klik())
            w.bind("<Enter>", lambda e: self._ton(LINE))
            w.bind("<Leave>", lambda e: self._ton(CARD_2))

    def _klik(self):
        if self.aktiv:
            self.komanda(self.reqem)

    def _ton(self, reng):
        if self.aktiv:
            self.config(bg=reng)
            self.label.config(bg=reng)

    def vurgula(self, reng, yazi_rengi=TUND):
        self.config(bg=reng)
        self.label.config(bg=reng, fg=yazi_rengi)

    def sondur(self):
        self.aktiv = False
        self.config(cursor="arrow")
        self.label.config(fg=MUTED)


class Kaydirilan(tk.Frame):
    """Siçan təkəri ilə sürüşən çərçivə."""

    def __init__(self, master, bg=BG):
        super().__init__(master, bg=bg)
        self.kanvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.cubuq = ttk.Scrollbar(self, orient="vertical",
                                   style="Dik.Vertical.TScrollbar",
                                   command=self.kanvas.yview)
        self.ic = tk.Frame(self.kanvas, bg=bg)
        self.pencere = self.kanvas.create_window((0, 0), window=self.ic, anchor="nw")
        self.kanvas.configure(yscrollcommand=self.cubuq.set)
        self.kanvas.pack(side="left", fill="both", expand=True)
        self.cubuq.pack(side="right", fill="y")

        self.ic.bind("<Configure>", self._olcu)
        self.kanvas.bind("<Configure>", self._kanvas_olcu)
        self.kanvas.bind("<Enter>", lambda e: self._tekerlek(True))
        self.kanvas.bind("<Leave>", lambda e: self._tekerlek(False))

    def _olcu(self, _=None):
        self.kanvas.configure(scrollregion=self.kanvas.bbox("all"))
        # Çubuq yalnız məzmun sığmayanda görünsün.
        lazimdir = self.ic.winfo_reqheight() > self.kanvas.winfo_height()
        if lazimdir and not self.cubuq.winfo_ismapped():
            self.cubuq.pack(side="right", fill="y")
        elif not lazimdir and self.cubuq.winfo_ismapped():
            self.cubuq.pack_forget()

    def _kanvas_olcu(self, hadise):
        self.kanvas.itemconfig(self.pencere, width=hadise.width)
        self._olcu()

    def _tekerlek(self, ac):
        if ac:
            self.bind_all("<MouseWheel>", self._sur)
            self.bind_all("<Button-4>", self._sur)
            self.bind_all("<Button-5>", self._sur)
        else:
            self.unbind_all("<MouseWheel>")
            self.unbind_all("<Button-4>")
            self.unbind_all("<Button-5>")

    def _sur(self, hadise):
        if hadise.num == 4:
            addim = -1
        elif hadise.num == 5:
            addim = 1
        else:
            addim = -1 if hadise.delta > 0 else 1
        self.kanvas.yview_scroll(addim * 2, "units")


def kart(master, **kw):
    return tk.Frame(master, bg=CARD, highlightbackground=LINE,
                    highlightthickness=1, **kw)


def basliq(master, metin, alt=None, fon=BG):
    ust = tk.Frame(master, bg=fon)
    tk.Label(ust, text=metin, bg=fon, fg=TEXT, font=F_H1).pack(anchor="w")
    if alt:
        tk.Label(ust, text=alt, bg=fon, fg=MUTED, font=F_BODY,
                 justify="left").pack(anchor="w", pady=(2, 0))
    return ust


def etiket(master, metin, fon=CARD):
    return tk.Label(master, text=metin.upper(), bg=fon, fg=MUTED, font=F_SMALL_B)


def faiz_rengi(faiz):
    if faiz >= 80:
        return YASIL
    if faiz >= 50:
        return SARI
    return QIRMIZI


# =============================================================================
#  ƏSAS TƏTBİQ
# =============================================================================
NAV = (
    ("ana", "Ana səhifə"),
    ("test", "Test"),
    ("biletler", "Biletlər"),
    ("sekiller", "Şəkillər"),
    ("loglar", "Loglar"),
    ("statistika", "Statistika"),
)

REJIMLER = (
    ("agilli", "Ağıllı test", "Zəif bildiyiniz suallar daha tez düşür."),
    ("sehvler", "Səhvlər üzərində", "Yalnız əvvəl səhv etdiyiniz suallar."),
    ("islenmemis", "Toxunulmamış suallar", "Heç vaxt cavablamadığınız suallar."),
    ("nisanlar", "Nişanladıqlarım", "Test zamanı ulduzladığınız suallar."),
    ("tesadufi", "Təsadüfi", "1540 sualdan qarışıq seçim."),
)


class Tetbiq(tk.Tk):
    def __init__(self):
        super().__init__()
        fontlari_qur()
        self.title("İmtahan Məşqçisi — 77 bilet")
        self.geometry("1060x720")
        self.minsize(920, 640)
        self.configure(bg=BG)

        self.baza = datalari_yukle()
        self.ayar = self.baza["ayarlar"]
        # Çeşidləmə vəziyyəti burada təyin olunur: tk.Tk tapılmayan atributu
        # Tcl-ə yönləndirdiyi üçün gec təyinat qarışıq xətalar verir.
        self.sira_sutunu = "ceki"
        self.sira_ters = True
        self.aktiv_ekran = "ana"
        self.test_gedir = False
        self.rejim = "agilli"
        self.kecid_serbest = False
        self.imtahan = False
        self.veziyyet = {}
        self.zolaq_xanalari = {}
        self._sekil_refleri = []
        self.axtaris = None
        self._kecid_id = None
        self._taymer_id = None
        self._setka_id = None

        self._stil()
        self._karkas()
        self.protocol("WM_DELETE_WINDOW", self.bagla)
        self.ekran_ana()

    # ------------------------------------------------------------- karkas
    def _stil(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Treeview", background=CARD, fieldbackground=CARD,
                    foreground=TEXT, rowheight=27, borderwidth=0, font=F_SMALL)
        s.configure("Treeview.Heading", background=CARD_2, foreground=MUTED,
                    borderwidth=0, font=F_SMALL, padding=6)
        s.map("Treeview.Heading", background=[("active", LINE)])
        s.map("Treeview", background=[("selected", MAVI)],
              foreground=[("selected", "#FFFFFF")])
        # Ad "Dik.Vertical.TScrollbar" olmalıdır: ttk layout-u orientasiya
        # prefiksinə görə axtarır, "Dik.TScrollbar" tapılmır.
        s.configure("Dik.Vertical.TScrollbar", background=CARD_2, troughcolor=BG,
                    borderwidth=0, arrowcolor=MUTED)
        s.map("Dik.Vertical.TScrollbar", background=[("active", LINE)])

    def _karkas(self):
        self.reyl = tk.Frame(self, bg=CARD, width=200)
        self.reyl.pack(side="left", fill="y")
        self.reyl.pack_propagate(False)

        logo = tk.Frame(self.reyl, bg=CARD)
        logo.pack(fill="x", padx=22, pady=(26, 8))
        tk.Label(logo, text="77", bg=CARD, fg=SARI,
                 font=(F_MONO[0], 26, "bold")).pack(anchor="w")
        tk.Label(logo, text="İMTAHAN MƏŞQÇİSİ", bg=CARD, fg=TEXT,
                 font=F_SMALL_B).pack(anchor="w")

        self.nav_dugmeler = {}
        for acar, ad in NAV:
            setir = tk.Frame(self.reyl, bg=CARD, cursor="hand2")
            setir.pack(fill="x", pady=1)
            zolaq = tk.Frame(setir, bg=CARD, width=3)
            zolaq.pack(side="left", fill="y")
            yazi = tk.Label(setir, text=ad, bg=CARD, fg=MUTED, font=F_BODY,
                            anchor="w", padx=19, pady=11)
            yazi.pack(side="left", fill="x", expand=True)
            for w in (setir, yazi):
                w.bind("<Button-1>", lambda e, a=acar: self.ekrana_get(a))
            self.nav_dugmeler[acar] = (setir, zolaq, yazi)

        alt = tk.Frame(self.reyl, bg=CARD)
        alt.pack(side="bottom", fill="x", padx=20, pady=18)
        self.reyl_seriya = tk.Label(alt, text="", bg=CARD, fg=MUTED,
                                    font=F_SMALL, justify="left")
        self.reyl_seriya.pack(anchor="w", pady=(0, 10))
        Dugme(alt, "Çıxış", self.bagla, "ikinci").pack(fill="x")

        self.govde = tk.Frame(self, bg=BG)
        self.govde.pack(side="left", fill="both", expand=True)

    def _nav_yenile(self):
        for acar, (setir, zolaq, yazi) in self.nav_dugmeler.items():
            secili = acar == self.aktiv_ekran
            zolaq.config(bg=SARI if secili else CARD)
            yazi.config(fg=TEXT if secili else MUTED,
                        bg=CARD_2 if secili else CARD,
                        font=F_BODY_B if secili else F_BODY)
            setir.config(bg=CARD_2 if secili else CARD)
        seriya = seriya_hesabla(self.baza)
        self.reyl_seriya.config(
            text=f"Ardıcıl {seriya} gün məşq" if seriya else "Bu gün hələ məşq yoxdur")

    def ekrana_get(self, acar):
        if self.test_gedir:
            if not messagebox.askyesno(
                    "Test davam edir",
                    "Testdən çıxılsın? Cavabladığınız suallar saxlanılıb, "
                    "amma testin nəticə ekranı göstərilməyəcək."):
                return
            self.test_gedir = False
            datalari_yadda_saxla(self.baza)
        {"ana": self.ekran_ana, "test": self.ekran_test_ayar,
         "biletler": self.ekran_biletler, "sekiller": self.ekran_sekiller,
         "loglar": self.ekran_loglar,
         "statistika": self.ekran_statistika}[acar]()

    def temizle(self, ekran=None):
        if self._kecid_id:
            self.after_cancel(self._kecid_id)
            self._kecid_id = None
        if self._taymer_id:
            self.after_cancel(self._taymer_id)
            self._taymer_id = None
        if self._setka_id:
            self.after_cancel(self._setka_id)
            self._setka_id = None
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        self.bilet_xanalari = []
        self._sekil_refleri = []
        for w in self.govde.winfo_children():
            w.destroy()
        self.unbind("<Key>")
        if ekran:
            self.aktiv_ekran = ekran
            self._nav_yenile()

    def bildiris(self, metin, ton="melumat"):
        rengler = {"melumat": (CARD_2, TEXT), "ugur": (YASIL, TUND),
                   "xeta": (QIRMIZI, "#FFFFFF")}
        fon, yazi = rengler[ton]
        qutu = tk.Label(self.govde, text=metin, bg=fon, fg=yazi, font=F_BODY_B,
                        padx=18, pady=10)
        qutu.place(relx=0.5, rely=1.0, y=-22, anchor="s")
        self.after(2600, qutu.destroy)

    def bagla(self):
        datalari_yadda_saxla(self.baza)
        self.destroy()

    # ------------------------------------------------------------ ANA SƏHİFƏ
    def ekran_ana(self):
        self.temizle("ana")
        st = umumi_statistika(self.baza)
        gun = self.baza["gunler"].get(bugun(), {"cavab": 0, "duz": 0})
        hedef = max(1, int(self.ayar["gunluk_hedef"]))

        sf = Kaydirilan(self.govde)
        sf.pack(fill="both", expand=True)
        p = tk.Frame(sf.ic, bg=BG)
        p.pack(fill="both", expand=True, padx=28, pady=24)

        basliq(p, "Ana səhifə",
               "77 bilet · hər biletdə 20 sual · səhv etdiyiniz suallar daha tez qayıdır"
               ).pack(fill="x")

        if DEMO_REJIM:
            tk.Label(p, text="cavablar.py tapılmadı — proqram nümunə cavablarla işləyir. "
                             "Faylı bu skriptin yanına qoyun.",
                     bg="#3A2E12", fg=SARI, font=F_SMALL, anchor="w",
                     padx=12, pady=8).pack(fill="x", pady=(16, 0))

        # Statistika zolağı
        zolaq = tk.Frame(p, bg=BG)
        zolaq.pack(fill="x", pady=(20, 0))
        for e, deyer, reng in (
            ("İşlənmiş sual", f"{st['islenmis']} / {len(self.baza['loglar'])}", TEXT),
            ("Hazırda düz bilinən", str(st["son_duz"]), YASIL),
            ("Hazırda səhv bilinən", str(st["son_sehv"]), QIRMIZI),
            ("Hazırkı faiz", f"{st['son_faiz']:.1f}%", SARI),
        ):
            k = kart(zolaq)
            k.pack(side="left", expand=True, fill="both", padx=(0, 10))
            etiket(k, e).pack(anchor="w", padx=14, pady=(12, 0))
            tk.Label(k, text=deyer, bg=CARD, fg=reng,
                     font=(F_MONO[0], 20, "bold")).pack(anchor="w", padx=14,
                                                        pady=(2, 12))

        # Gündəlik hədəf
        h = kart(p)
        h.pack(fill="x", pady=(10, 0))
        ust = tk.Frame(h, bg=CARD)
        ust.pack(fill="x", padx=20, pady=(16, 8))
        etiket(ust, "Bu günün hədəfi").pack(side="left")
        tk.Label(ust, text=f"{gun['cavab']} / {hedef} sual", bg=CARD,
                 fg=TEXT, font=F_BODY_B).pack(side="right")
        cig = tk.Frame(h, bg=CARD_2, height=8)
        cig.pack(fill="x", padx=20)
        cig.pack_propagate(False)
        pay = min(1.0, gun["cavab"] / hedef)
        tk.Frame(cig, bg=YASIL if pay >= 1 else SARI).place(relwidth=pay, relheight=1)
        alt_yazi = (f"Bu gün {gun['duz']} doğru cavab. Hədəf tamamlandı."
                    if pay >= 1 else
                    f"Hədəfə {hedef - gun['cavab']} sual qalıb.")
        tk.Label(h, text=alt_yazi, bg=CARD, fg=MUTED, font=F_SMALL).pack(
            anchor="w", padx=20, pady=(8, 16))

        # Sürətli başlanğıc
        setir = tk.Frame(p, bg=BG)
        setir.pack(fill="x", pady=(14, 0))

        sol = kart(setir)
        sol.pack(side="left", fill="both", expand=True, padx=(0, 10))
        tk.Label(sol, text="Sürətli başlanğıc", bg=CARD, fg=TEXT,
                 font=F_H2).pack(anchor="w", padx=20, pady=(18, 4))
        tk.Label(sol, text="Ağıllı test — çəkiyə görə seçilmiş suallar.",
                 bg=CARD, fg=MUTED, font=F_BODY, wraplength=250,
                 justify="left").pack(anchor="w", padx=20)
        qutu = tk.Frame(sol, bg=CARD)
        qutu.pack(anchor="w", padx=20, pady=(16, 20))
        for n in (10, 20, 40):
            Dugme(qutu, f"{n} sual", lambda x=n: self.testi_basla("agilli", x),
                  "esas" if n == 20 else "ikinci").pack(side="left", padx=(0, 8))

        sag = kart(setir)
        sag.pack(side="left", fill="both", expand=True)
        tk.Label(sag, text="Səhvlərin üstünə get", bg=CARD, fg=TEXT,
                 font=F_H2).pack(anchor="w", padx=20, pady=(18, 4))
        sehvli = sum(1 for i in self.baza["loglar"].values() if i["sehv"] > 0)
        tk.Label(sag, text=f"{sehvli} sualda ən azı bir dəfə səhv etmisiniz.",
                 bg=CARD, fg=MUTED, font=F_BODY, wraplength=250,
                 justify="left").pack(anchor="w", padx=20)
        qutu2 = tk.Frame(sag, bg=CARD)
        qutu2.pack(anchor="w", padx=20, pady=(16, 20))
        Dugme(qutu2, "20 səhv sualı", lambda: self.testi_basla("sehvler", 20),
              "qirmizi").pack(side="left", padx=(0, 8))
        Dugme(qutu2, "Rejimlər", self.ekran_test_ayar, "ikinci").pack(side="left")

        # İmtahan rejimi
        im = tk.Frame(p, bg=CARD, highlightbackground=SARI, highlightthickness=2)
        im.pack(fill="x", pady=(14, 0))
        sol_i = tk.Frame(im, bg=CARD)
        sol_i.pack(side="left", fill="both", expand=True, padx=20, pady=18)
        tk.Label(sol_i, text="İmtahan rejimi", bg=CARD, fg=SARI, font=F_H2).pack(
            anchor="w")
        tk.Label(sol_i, text=f"{IMTAHAN_SUAL} təsadüfi biletdən {IMTAHAN_SUAL} sual · "
                             f"{IMTAHAN_SEHV_HEDDI}-ci səhvdə imtahan dayanır.",
                 bg=CARD, fg=MUTED, font=F_BODY, wraplength=430,
                 justify="left").pack(anchor="w", pady=(2, 0))
        Dugme(im, "İmtahana gir", self.imtahan_basla, "esas").pack(
            side="right", padx=20)

        # Ayarlar
        a = kart(p)
        a.pack(fill="x", pady=(14, 0))
        tk.Label(a, text="Ayarlar", bg=CARD, fg=TEXT, font=F_H2).pack(
            anchor="w", padx=20, pady=(18, 10))
        s1 = tk.Frame(a, bg=CARD)
        s1.pack(fill="x", padx=20, pady=(0, 6))
        tk.Label(s1, text="Gündəlik hədəf (sual)", bg=CARD, fg=MUTED,
                 font=F_BODY).pack(side="left")
        self.hedef_deyisen = tk.StringVar(value=str(hedef))
        sp = tk.Spinbox(s1, from_=5, to=400, increment=5, width=6,
                        textvariable=self.hedef_deyisen, font=F_MONO, bg=CARD_2,
                        fg=TEXT, buttonbackground=CARD_2, insertbackground=TEXT,
                        relief="flat", justify="center", highlightthickness=1,
                        highlightbackground=LINE, command=self.hedefi_yaz)
        sp.pack(side="left", padx=12)
        sp.bind("<FocusOut>", lambda e: self.hedefi_yaz())
        sp.bind("<Return>", lambda e: self.hedefi_yaz())

        self.avto_deyisen = tk.BooleanVar(value=bool(self.ayar["avto_kecid"]))
        cb = tk.Checkbutton(a, text="Cavabdan sonra növbəti suala avtomatik keç",
                            variable=self.avto_deyisen, command=self.avtonu_yaz,
                            bg=CARD, fg=TEXT, font=F_BODY, activebackground=CARD,
                            activeforeground=TEXT, selectcolor=CARD_2,
                            highlightthickness=0, bd=0, cursor="hand2")
        cb.pack(anchor="w", padx=17, pady=(4, 18))

    def hedefi_yaz(self):
        try:
            self.ayar["gunluk_hedef"] = max(5, int(self.hedef_deyisen.get()))
        except (ValueError, tk.TclError):
            pass
        datalari_yadda_saxla(self.baza)

    def avtonu_yaz(self):
        self.ayar["avto_kecid"] = bool(self.avto_deyisen.get())
        datalari_yadda_saxla(self.baza)

    # ------------------------------------------------------------ TEST AYARI
    def ekran_test_ayar(self):
        self.temizle("test")
        dib = tk.Frame(self.govde, bg=BG)
        dib.pack(side="bottom", fill="x", padx=28, pady=(16, 20))
        Dugme(dib, "Testə başla", self.secilmis_testi_basla, "esas").pack(side="left")
        Dugme(dib, f"İmtahan rejimi ({IMTAHAN_SUAL} sual)", self.imtahan_basla,
              "ikinci").pack(side="left", padx=10)
        tk.Frame(self.govde, bg=LINE, height=1).pack(side="bottom", fill="x")

        sf = Kaydirilan(self.govde)
        sf.pack(fill="both", expand=True)
        p = tk.Frame(sf.ic, bg=BG)
        p.pack(fill="both", expand=True, padx=28, pady=24)

        basliq(p, "Test qur", "Rejimi və sual sayını seçin.").pack(fill="x")

        etiket(p, "Rejim", BG).pack(anchor="w", pady=(22, 8))
        self.rejim_kartlari = {}
        for acar, ad, izah in REJIMLER:
            k = tk.Frame(p, bg=CARD, highlightbackground=LINE, highlightthickness=1,
                         cursor="hand2")
            k.pack(fill="x", pady=(0, 8))
            ic = tk.Frame(k, bg=CARD)
            ic.pack(fill="x", padx=18, pady=12)
            b1 = tk.Label(ic, text=ad, bg=CARD, fg=TEXT, font=F_BODY_B)
            b1.pack(anchor="w")
            b2 = tk.Label(ic, text=izah, bg=CARD, fg=MUTED, font=F_SMALL)
            b2.pack(anchor="w")
            if acar in ("agilli", "tesadufi"):
                mevcud = len(self.baza["loglar"])
            else:
                mevcud = len(acarlari_sec(self.baza, acar, 10000))
            say = tk.Label(k, text=str(mevcud),
                           bg=CARD, fg=MUTED, font=F_MONO)
            say.place(relx=1.0, rely=0.5, x=-20, anchor="e")
            for w in (k, ic, b1, b2, say):
                w.bind("<Button-1>", lambda e, a=acar: self.rejim_sec(a))
            self.rejim_kartlari[acar] = (k, ic, b1, b2, say)

        etiket(p, "Sual sayı", BG).pack(anchor="w", pady=(14, 8))
        self.say_deyisen = tk.IntVar(value=20)
        setir = tk.Frame(p, bg=BG)
        setir.pack(anchor="w")
        self.say_dugmeleri = {}
        for n in (5, 10, 20, 40, 77):
            d = tk.Label(setir, text=str(n), bg=CARD_2, fg=TEXT, font=F_BODY_B,
                         width=5, pady=8, cursor="hand2")
            d.pack(side="left", padx=(0, 8))
            d.bind("<Button-1>", lambda e, x=n: self.say_sec(x))
            self.say_dugmeleri[n] = d
        self.say_sec(20)
        self.rejim_sec(self.rejim)

    def rejim_sec(self, acar):
        self.rejim = acar
        for a, (k, ic, b1, b2, say) in self.rejim_kartlari.items():
            secili = a == acar
            fon = CARD_2 if secili else CARD
            k.config(bg=fon, highlightbackground=SARI if secili else LINE,
                     highlightthickness=2 if secili else 1)
            for w in (ic, b1, b2, say):
                w.config(bg=fon)
            b1.config(fg=SARI if secili else TEXT)

    def say_sec(self, n):
        self.say_deyisen.set(n)
        for k, d in self.say_dugmeleri.items():
            secili = k == n
            d.config(bg=SARI if secili else CARD_2, fg=TUND if secili else TEXT)

    def secilmis_testi_basla(self):
        self.testi_basla(self.rejim, self.say_deyisen.get())

    def testi_basla(self, rejim, say):
        acarlar = acarlari_sec(self.baza, rejim, say)
        if not acarlar:
            mesaj = {"sehvler": "Səhv etdiyiniz sual yoxdur — əvvəlcə bir test işləyin.",
                     "islenmemis": "Bütün suallara ən azı bir dəfə baxmısınız.",
                     "nisanlar": "Hələ sual nişanlamamısınız. Test zamanı ☆ düyməsini basın."}
            self.bildiris(mesaj.get(rejim, "Uyğun sual tapılmadı."), "xeta")
            return
        ad = dict((a, b) for a, b, _ in REJIMLER).get(rejim, "Test")
        self.test_basla(acarlar, ad)

    def bilet_basla(self, no):
        if no not in cevap_anahtari:
            self.bildiris(f"Bilet nömrəsi 1 ilə {BILET_SAYI} arasında olmalıdır.", "xeta")
            return
        self.test_basla([f"{no}-{s}" for s in range(1, BILET_SUAL_SAYI + 1)],
                        f"Bilet {no}", kecid_serbest=True)

    def imtahan_basla(self):
        """10 təsadüfi biletdən 10 təsadüfi sual. 2 səhv — kəsilmə."""
        biletler = random.sample(list(cevap_anahtari.keys()), min(IMTAHAN_SUAL, BILET_SAYI))
        acarlar = [f"{b}-{random.randint(1, BILET_SUAL_SAYI)}" for b in biletler]
        self.test_basla(acarlar, "İmtahan", imtahan=True)

    # ----------------------------------------------------------------- TEST
    def test_basla(self, acarlar, ad, kecid_serbest=False, imtahan=False):
        self.acarlar = acarlar
        self.test_adi = ad
        self.kecid_serbest = kecid_serbest
        self.imtahan = imtahan
        self.veziyyet = {}
        self.indeks = 0
        self.duzler = 0
        self.sehvler = 0
        self.sehv_siyahisi = []
        self.sehv_acarlar = []
        self.baslama = time.time()
        self.test_gedir = True
        self.test_ekrani()

    def test_ekrani(self):
        self.temizle("test")
        acar = self.acarlar[self.indeks]
        bilet_no, sual_no = map(int, acar.split("-"))
        self.duzgun = cevap_anahtari[bilet_no][sual_no - 1]
        self.cavablandi = False

        p = tk.Frame(self.govde, bg=BG)
        p.pack(fill="both", expand=True, padx=28, pady=24)

        ust = tk.Frame(p, bg=BG)
        ust.pack(fill="x")
        tk.Label(ust, text=self.test_adi, bg=BG, fg=TEXT, font=F_H2).pack(side="left")
        sag = tk.Frame(ust, bg=BG)
        sag.pack(side="right")
        self.taymer_yazi = tk.Label(sag, text="00:00", bg=BG, fg=MUTED, font=F_MONO)
        self.taymer_yazi.pack(side="right", padx=(16, 0))
        tk.Label(sag, text=f"{self.indeks + 1} / {len(self.acarlar)}",
                 bg=BG, fg=TEXT, font=F_MONO).pack(side="right", padx=(16, 0))
        self.sehv_sayqac = tk.Label(sag, text=f"✗ {self.sehvler}", bg=BG,
                                    fg=QIRMIZI, font=F_MONO)
        self.sehv_sayqac.pack(side="right", padx=(12, 0))
        self.duz_sayqac = tk.Label(sag, text=f"✓ {self.duzler}", bg=BG,
                                   fg=YASIL, font=F_MONO)
        self.duz_sayqac.pack(side="right")
        self.taymeri_isle()

        # Tərəqqi zolağı
        zolaq = tk.Frame(p, bg=CARD_2, height=4)
        zolaq.pack(fill="x", pady=(10, 0))
        zolaq.pack_propagate(False)
        tk.Frame(zolaq, bg=SARI).place(relwidth=self.indeks / len(self.acarlar),
                                       relheight=1)

        # Sual zolağı — bilet rejimində suallar arasında sərbəst keçid
        self.zolaq_xanalari = {}
        if self.kecid_serbest:
            xetler = tk.Frame(p, bg=BG)
            xetler.pack(fill="x", pady=(14, 0))
            for i, a in enumerate(self.acarlar):
                nomre = a.split("-")[1]
                x = tk.Label(xetler, text=nomre, bg=CARD_2, fg=TEXT, font=F_SMALL_B,
                             pady=6, cursor="hand2",
                             highlightthickness=2, highlightbackground=BG)
                x.grid(row=0, column=i, sticky="ew", padx=2)
                xetler.columnconfigure(i, weight=1, minsize=22)
                x.bind("<Button-1>", lambda e, k=i: self.suala_get(k))
                self.zolaq_xanalari[i] = x
            self.zolagi_boya()

        # Sual "nişanı" — şəkil varsa şəkil, yoxsa böyük nişan lövhəsi
        merkez = kart(p)
        merkez.pack(fill="both", expand=True, pady=18)
        ic = tk.Frame(merkez, bg=CARD)
        ic.place(relx=0.5, rely=0.5, anchor="center")

        yol = sekil_yolu(acar)
        sekil = None
        if yol:
            self.update_idletasks()
            en = (self.winfo_width() or 1060) - 200 - 130
            boy = (self.winfo_height() or 720) - (430 if self.kecid_serbest else 390)
            sekil = sekil_yukle(yol, en, boy)

        if sekil is not None:
            self._sekil_refleri.append(sekil)
            nisan = tk.Frame(ic, bg=CARD, highlightbackground=SARI, highlightthickness=2)
            nisan.pack(pady=(0, 10))
            tk.Label(nisan, text=f" BİLET {bilet_no:02d} · SUAL {sual_no:02d} ",
                     bg=CARD, fg=SARI, font=(F_MONO[0], 13, "bold"),
                     padx=8, pady=3).pack()
            qab = tk.Frame(ic, bg=LINE, cursor="hand2")
            qab.pack()
            sekil_etiketi = tk.Label(qab, image=sekil, bg=CARD, cursor="hand2")
            sekil_etiketi.pack(padx=1, pady=1)
            for w in (qab, sekil_etiketi):
                w.bind("<Button-1>", lambda e, a=acar: self.sekli_ac(a))
            tk.Label(ic, text="Şəkli böyütmək üçün üzərinə toxunun",
                     bg=CARD, fg=MUTED, font=F_SMALL).pack(pady=(6, 0))
        else:
            etiket(ic, "Bilet · Sual").pack()
            nisan = tk.Frame(ic, bg=CARD, highlightbackground=SARI, highlightthickness=3)
            nisan.pack(pady=(8, 0))
            tk.Label(nisan, text=f" {bilet_no:02d} · {sual_no:02d} ", bg=CARD,
                     fg=SARI, font=F_PLATE, padx=14, pady=6).pack()

            # Bu sualın keçmişi
            log = self.baza["loglar"][acar]
            if log["baxis"]:
                gecmis = (f"Əvvəl {log['baxis']} dəfə: {log['duz']} doğru, "
                          f"{log['sehv']} səhv")
            else:
                gecmis = "Bu suala ilk dəfə baxırsınız"
            tk.Label(ic, text=gecmis, bg=CARD, fg=MUTED, font=F_SMALL).pack(pady=(10, 0))
            if yol:
                tk.Label(ic, text="Şəkil açıla bilmədi — faylı yenidən əlavə edin.",
                         bg=CARD, fg=QIRMIZI, font=F_SMALL).pack(pady=(6, 0))
            else:
                tk.Label(ic, text="Kitabdakı bu sualın cavabını seçin",
                         bg=CARD, fg=MUTED, font=F_BODY).pack(pady=(8, 0))

        self.dugmeler = {}
        setir = tk.Frame(ic, bg=CARD)
        setir.pack(pady=(18, 4))
        for n in range(1, 6):
            d = CavabDugmesi(setir, n, self.cavabla)
            d.pack(side="left", padx=6)
            self.dugmeler[n] = d

        ipucu = ("1–5 rəqəmləri ilə cavab · ◂ ▸ oxları ilə suallar arası keçid"
                 if self.kecid_serbest else
                 "1–5 rəqəmləri ilə cavab · N nişan" +
                 ("" if self.imtahan else " · S ötür"))
        self.reaksiya = tk.Label(ic, text=ipucu, bg=CARD, fg=MUTED, font=F_BODY)
        self.reaksiya.pack(pady=(14, 0))

        alt = tk.Frame(p, bg=BG)
        alt.pack(fill="x")
        Dugme(alt, "Testi bitir" if self.kecid_serbest else "Testi dayandır",
              self.testi_dayandir, "ikinci").pack(side="left")
        self.nisan_dugme = Dugme(alt, self._nisan_metni(acar), self.nisanla, "ikinci")
        self.nisan_dugme.pack(side="left", padx=8)
        Dugme(alt, "Şəkil ⧉" if sekil_yolu(acar) else "Şəkil əlavə et",
              lambda a=acar: self.sekil_idaresi(a, self.test_ekrani),
              "ikinci").pack(side="left")
        if not self.imtahan:
            Dugme(alt, "Ötür", self.otur, "ikinci").pack(side="left", padx=8)
        self.novbeti_dugme = Dugme(alt, "Növbəti  ▸", self.novbeti, "esas")

        if self.indeks in self.veziyyet:
            self.cavabi_goster(*self.veziyyet[self.indeks], yeni=False)

        self.bind("<Key>", self.klaviatura)
        self.focus_set()

    # -------- sual zolağı
    def zolagi_boya(self):
        for i, x in self.zolaq_xanalari.items():
            veziyyet = self.veziyyet.get(i)
            if veziyyet is None:
                fon, yazi = CARD_2, TEXT
            else:
                fon, yazi = (YASIL, TUND) if veziyyet[1] else (QIRMIZI, "#FFFFFF")
            x.config(bg=fon, fg=yazi,
                     highlightbackground=SARI if i == self.indeks else BG)

    def suala_get(self, i):
        if i == self.indeks:
            return
        if self._kecid_id:
            self.after_cancel(self._kecid_id)
            self._kecid_id = None
        self.indeks = i
        self.test_ekrani()

    def taymeri_isle(self):
        if not self.test_gedir:
            return
        try:
            self.taymer_yazi.config(text=vaxt_formati(time.time() - self.baslama))
        except tk.TclError:
            return
        self._taymer_id = self.after(1000, self.taymeri_isle)

    def _nisan_metni(self, acar):
        return "★ Nişanlı" if acar in self.baza["nisanlar"] else "☆ Nişanla"

    def nisanla(self):
        acar = self.acarlar[self.indeks]
        if acar in self.baza["nisanlar"]:
            self.baza["nisanlar"].remove(acar)
            self.bildiris("Nişan götürüldü")
        else:
            self.baza["nisanlar"].append(acar)
            self.bildiris("Sual nişanlandı", "ugur")
        self.nisan_dugme.label.config(text=self._nisan_metni(acar))

    def otur(self):
        if self.indeks >= len(self.acarlar) - 1:
            self.bitir()
        else:
            self.indeks += 1
            self.test_ekrani()

    def klaviatura(self, hadise):
        reqem = None
        if len(hadise.char) == 1 and hadise.char in "12345":
            reqem = int(hadise.char)
        elif hadise.keysym in ("KP_1", "KP_2", "KP_3", "KP_4", "KP_5"):
            reqem = int(hadise.keysym[-1])

        if reqem is not None:
            if not self.cavablandi:
                self.cavabla(reqem)
        elif hadise.keysym in ("Return", "space") and self.cavablandi:
            self.novbeti()
        elif hadise.keysym.lower() == "n":
            self.nisanla()
        elif hadise.keysym.lower() == "s" and not self.cavablandi:
            self.otur()
        elif hadise.keysym == "Right":
            self.novbeti()
        elif hadise.keysym == "Left" and self.indeks > 0:
            self.suala_get(self.indeks - 1)
        elif hadise.keysym == "Escape":
            self.testi_dayandir()

    def cavabla(self, secim):
        if self.cavablandi:
            return
        acar = self.acarlar[self.indeks]
        duzdur = suali_qiymetlendir(self.baza, acar, secim, self.duzgun)
        gun_qeyd(self.baza, duzdur)
        self.veziyyet[self.indeks] = (secim, duzdur)

        if duzdur:
            self.duzler += 1
        else:
            self.sehvler += 1
            b, s = acar.split("-")
            self.sehv_siyahisi.append((b, s, secim, self.duzgun))
            self.sehv_acarlar.append(acar)

        self.cavabi_goster(secim, duzdur, yeni=True)

    def cavabi_goster(self, secim, duzdur, yeni=True):
        """Cavab verilmiş sualın görünüşü — həm yeni cavabda, həm geri qayıdanda."""
        self.cavablandi = True
        for d in self.dugmeler.values():
            d.sondur()
        self.dugmeler[self.duzgun].vurgula(YASIL)

        if duzdur:
            self.reaksiya.config(text="Doğrudur", fg=YASIL, font=F_BODY_B)
        else:
            self.dugmeler[secim].vurgula(QIRMIZI, "#FFFFFF")
            self.reaksiya.config(text=f"Səhvdir — düzgün cavab {self.duzgun}",
                                 fg=QIRMIZI, font=F_BODY_B)

        self.duz_sayqac.config(text=f"✓ {self.duzler}")
        self.sehv_sayqac.config(text=f"✗ {self.sehvler}")
        self.zolagi_boya()

        # İmtahan rejimi: ikinci səhvdə test avtomatik bağlanır.
        if self.imtahan and self.sehvler >= IMTAHAN_SEHV_HEDDI and yeni:
            self.reaksiya.config(text=f"{IMTAHAN_SEHV_HEDDI}-ci səhv — imtahan dayandırılır",
                                 fg=QIRMIZI, font=F_BODY_B)
            self.novbeti_dugme.label.config(text="Nəticəni gör  ▸")
            self.novbeti_dugme.pack(side="right")
            self._kecid_id = self.after(1800, self.bitir)
            return

        sonuncu = self.indeks == len(self.acarlar) - 1
        self.novbeti_dugme.label.config(
            text="Nəticəni gör  ▸" if sonuncu else "Növbəti  ▸")
        self.novbeti_dugme.pack(side="right")

        if yeni and self.ayar["avto_kecid"] and not sonuncu:
            self._kecid_id = self.after(1200 if duzdur else 2000, self.novbeti)

    def novbeti(self):
        if self._kecid_id:
            self.after_cancel(self._kecid_id)
            self._kecid_id = None
        if self.imtahan and self.sehvler >= IMTAHAN_SEHV_HEDDI:
            self.bitir()
            return
        if self.kecid_serbest and self.indeks == len(self.acarlar) - 1:
            qalan = [i for i in range(len(self.acarlar)) if i not in self.veziyyet]
            if qalan:
                self.suala_get(qalan[0])
                return
        self.indeks += 1
        if self.indeks >= len(self.acarlar):
            self.bitir()
        else:
            self.test_ekrani()

    def bitir(self):
        self.test_gedir = False
        if self.duzler + self.sehvler:
            sessiya_yaz(self.baza, self.test_adi, self.duzler, self.sehvler,
                        time.time() - self.baslama)
        datalari_yadda_saxla(self.baza)
        self.netice()

    def testi_dayandir(self):
        self.test_gedir = False
        datalari_yadda_saxla(self.baza)
        if self.duzler + self.sehvler:
            sessiya_yaz(self.baza, self.test_adi, self.duzler, self.sehvler,
                        time.time() - self.baslama)
            self.netice()
        else:
            self.ekran_ana()

    # --------------------------------------------------------------- NƏTİCƏ
    def netice(self):
        self.temizle("test")
        cem = self.duzler + self.sehvler
        faiz = (self.duzler / cem * 100) if cem else 0
        reng = faiz_rengi(faiz)
        keçen = time.time() - self.baslama

        # Düymələr həmişə görünsün deyə alt panel əvvəlcə yerləşdirilir.
        alt = tk.Frame(self.govde, bg=BG)
        alt.pack(side="bottom", fill="x", padx=28, pady=(16, 20))
        tk.Frame(self.govde, bg=LINE, height=1).pack(side="bottom", fill="x")

        sf = Kaydirilan(self.govde)
        sf.pack(fill="both", expand=True)
        p = tk.Frame(sf.ic, bg=BG)
        p.pack(fill="both", expand=True, padx=28, pady=24)

        if self.imtahan:
            kecdi = cem >= IMTAHAN_SUAL and self.sehvler < IMTAHAN_SEHV_HEDDI
            if kecdi:
                verdikt, izah, vreng = ("SİZ İMTAHANI UĞURLA KEÇDİNİZ",
                                        f"{IMTAHAN_SUAL} sualdan {self.duzler} doğru cavab.",
                                        YASIL)
            elif self.sehvler >= IMTAHAN_SEHV_HEDDI:
                verdikt, izah, vreng = ("SİZ KƏSİLDİNİZ",
                                        f"{IMTAHAN_SEHV_HEDDI} səhvə yol verdiniz — "
                                        f"imtahan {cem}-ci sualda dayandırıldı.", QIRMIZI)
            else:
                verdikt, izah, vreng = ("İMTAHAN YARIMÇIQ QALDI",
                                        f"{IMTAHAN_SUAL} sualdan {cem}-nə cavab verdiniz.",
                                        SARI)
            lovhe = tk.Frame(p, bg=vreng)
            lovhe.pack(fill="x")
            tk.Label(lovhe, text=verdikt, bg=vreng, fg=TUND,
                     font=(F_BODY[0], 17, "bold"), pady=16).pack()
            tk.Label(lovhe, text=izah, bg=vreng, fg=TUND, font=F_BODY).pack(
                pady=(0, 16))
            tk.Label(p, text=f"Qayda: {IMTAHAN_SUAL} sual · "
                             f"{IMTAHAN_SEHV_HEDDI - 1} səhvə icazə var",
                     bg=BG, fg=MUTED, font=F_SMALL).pack(anchor="w", pady=(8, 0))
        else:
            basliq(p, "Test bitdi", self.test_adi).pack(fill="x")

        k = kart(p)
        k.pack(fill="x", pady=18)
        ic = tk.Frame(k, bg=CARD)
        ic.pack(pady=24)
        tk.Label(ic, text=f"{faiz:.0f}%", bg=CARD, fg=reng,
                 font=(F_MONO[0], 52, "bold")).pack()
        tk.Label(ic, text=f"{self.duzler} doğru · {self.sehvler} səhv · {cem} sual",
                 bg=CARD, fg=MUTED, font=F_BODY).pack(pady=(4, 0))
        orta = keçen / cem if cem else 0
        tk.Label(ic, text=f"Müddət {vaxt_formati(keçen)} · sual başına {orta:.0f} saniyə",
                 bg=CARD, fg=MUTED, font=F_SMALL).pack(pady=(6, 0))

        if self.sehv_siyahisi:
            etiket(p, "Səhv cavablandı", BG).pack(anchor="w")
            qutu = kart(p)
            qutu.pack(fill="both", expand=True, pady=(6, 0))
            kanvas = tk.Text(qutu, bg=CARD, fg=TEXT, font=F_MONO, relief="flat",
                             height=min(8, max(2, len(self.sehv_siyahisi))),
                             padx=16, pady=12, wrap="none",
                             highlightthickness=0)
            kanvas.pack(fill="both", expand=True)
            for b, s, verilen, duzgun in self.sehv_siyahisi:
                kanvas.insert("end", f"Bilet {b:>2} · Sual {s:>2}   "
                                     f"sizin: {verilen}   düzgün: {duzgun}\n")
            kanvas.config(state="disabled")
        else:
            tk.Label(p, text="Bütün cavablar doğrudur.", bg=BG, fg=YASIL,
                     font=F_BODY_B).pack(anchor="w", pady=6)

        Dugme(alt, "Ana səhifə", self.ekran_ana, "ikinci").pack(side="left")
        Dugme(alt, "Yeni imtahan" if self.imtahan else "Eyni rejimdə yenidən",
              self.yeniden, "esas" if self.imtahan else "ikinci").pack(
            side="left", padx=8)
        if self.sehv_acarlar:
            Dugme(alt, f"Səhvləri təkrarla ({len(self.sehv_acarlar)})",
                  self.sehvleri_tekrarla,
                  "ikinci" if self.imtahan else "esas").pack(side="left")

    def yeniden(self):
        if self.imtahan:
            self.imtahan_basla()
        elif self.test_adi.startswith("Bilet"):
            self.bilet_basla(int(self.test_adi.split()[1]))
        else:
            tersi = {b: a for a, b, _ in REJIMLER}
            self.testi_basla(tersi.get(self.test_adi, "agilli"), len(self.acarlar))

    def sehvleri_tekrarla(self):
        acarlar = list(dict.fromkeys(self.sehv_acarlar))
        random.shuffle(acarlar)
        self.test_basla(acarlar, "Səhvlərin təkrarı", kecid_serbest=True)

    # -------------------------------------------------------------- BİLETLƏR
    def ekran_biletler(self):
        self.temizle("biletler")
        stat = bilet_statistikasi(self.baza)

        p = tk.Frame(self.govde, bg=BG)
        p.pack(fill="both", expand=True, padx=28, pady=24)
        basliq(p, "Biletlər",
               "Xanaya toxunun — həmin biletin 20 sualı sırayla açılır.").pack(fill="x")

        sf = Kaydirilan(p)
        sf.pack(fill="both", expand=True, pady=(18, 0))
        setka = tk.Frame(sf.ic, bg=BG)
        setka.pack(anchor="w")

        self.bilet_xanalari = []
        for i in range(1, BILET_SAYI + 1):
            d = stat[i]
            if d["islenmis"] == 0:
                fon, yazi = CARD, MUTED
            else:
                fon, yazi = faiz_rengi(d["faiz"]), TUND
            xana = tk.Frame(setka, bg=fon, highlightbackground=LINE,
                            highlightthickness=1, cursor="hand2", width=82, height=58)
            xana.pack_propagate(False)
            self.bilet_xanalari.append(xana)
            l1 = tk.Label(xana, text=f"{i:02d}", bg=fon, fg=yazi,
                          font=(F_MONO[0], 16, "bold"))
            l1.pack(pady=(8, 0))
            alt_metin = "—" if d["islenmis"] == 0 else f"{d['islenmis']}/20 · {d['faiz']:.0f}%"
            l2 = tk.Label(xana, text=alt_metin, bg=fon, fg=yazi, font=(F_BODY[0], 7))
            l2.pack()
            for w in (xana, l1, l2):
                w.bind("<Button-1>", lambda e, n=i: self.bilet_basla(n))

        self.setka_sutun = 0
        sf.kanvas.bind("<Configure>", self.setkani_duz, add="+")
        self._setka_id = self.after(60, lambda: self.ilk_duzulus(sf))

        efsane = tk.Frame(p, bg=BG)
        efsane.pack(fill="x", pady=(14, 0))
        for reng, metin in ((CARD, "toxunulmamış"), (QIRMIZI, "50%-dən aşağı"),
                            (SARI, "50–79%"), (YASIL, "80% və yuxarı")):
            q = tk.Frame(efsane, bg=BG)
            q.pack(side="left", padx=(0, 18))
            tk.Frame(q, bg=reng, width=14, height=14).pack(side="left")
            tk.Label(q, text=metin, bg=BG, fg=MUTED, font=F_SMALL).pack(
                side="left", padx=6)

    def ilk_duzulus(self, sf):
        self._setka_id = None
        try:
            self.setkani_duz(en=sf.kanvas.winfo_width())
        except tk.TclError:
            pass

    def setkani_duz(self, hadise=None, en=None):
        """Pəncərənin eninə görə sütun sayını yenidən hesablayır."""
        if not getattr(self, "bilet_xanalari", None):
            return
        en = en if en is not None else hadise.width
        sutun = max(4, min(11, (en - 8) // 90))
        if sutun == self.setka_sutun:
            return
        self.setka_sutun = sutun
        try:
            for i, xana in enumerate(self.bilet_xanalari):
                xana.grid(row=i // sutun, column=i % sutun, padx=4, pady=4)
        except tk.TclError:
            self.bilet_xanalari = []

    # ---------------------------------------------------------------- ŞƏKİL
    def sekli_ac(self, acar):
        """Şəkli ayrıca pəncərədə tam ölçüdə göstərir."""
        yol = sekil_yolu(acar)
        if not yol:
            return
        b, s = acar.split("-")
        pen = tk.Toplevel(self)
        pen.title(f"Bilet {b} · Sual {s}")
        pen.configure(bg=BG)
        sekil = sekil_yukle(yol, self.winfo_screenwidth() - 140,
                            self.winfo_screenheight() - 200)
        if sekil is None:
            pen.destroy()
            self.bildiris("Şəkil açıla bilmədi.", "xeta")
            return
        etiket_ = tk.Label(pen, image=sekil, bg=BG)
        etiket_.image = sekil
        etiket_.pack(padx=14, pady=14)
        Dugme(pen, "Bağla", pen.destroy, "ikinci").pack(pady=(0, 14))
        pen.bind("<Escape>", lambda e: pen.destroy())
        pen.transient(self)

    def sekil_sec(self, acar, sonra=None):
        """Fayl seçib bu suala bağlayır."""
        tipler = [("Şəkil faylları", "*.png *.gif *.jpg *.jpeg *.jfif *.bmp *.webp"),
                  ("Bütün fayllar", "*.*")]
        b, s = acar.split("-")
        yol = filedialog.askopenfilename(
            title=f"Bilet {b} · Sual {s} üçün şəkil seçin", filetypes=tipler)
        if not yol:
            return False
        ugur, mesaj = sekil_elave(acar, yol)
        self.bildiris(f"Bilet {b} · Sual {s}: {mesaj}", "ugur" if ugur else "xeta")
        if ugur and sonra:
            sonra()
        return ugur

    def sekil_idaresi(self, acar, sonra=None):
        """Şəkil yoxdursa birbaşa fayl seçdirir, varsa idarə pəncərəsi açır."""
        if not sekil_yolu(acar):
            self.sekil_sec(acar, sonra)
            return

        b, s = acar.split("-")
        pen = tk.Toplevel(self)
        pen.title(f"Bilet {b} · Sual {s} — şəkil")
        pen.configure(bg=BG)
        pen.transient(self)
        sekil = sekil_yukle(sekil_yolu(acar), 620, 460)
        if sekil is not None:
            lbl = tk.Label(pen, image=sekil, bg=BG)
            lbl.image = sekil
            lbl.pack(padx=14, pady=14)

        setir = tk.Frame(pen, bg=BG)
        setir.pack(padx=14, pady=(0, 14))

        def deyis():
            pen.destroy()
            self.sekil_sec(acar, sonra)

        def sil():
            if messagebox.askyesno("Şəkli sil",
                                   f"Bilet {b} · Sual {s} şəkli silinsin?", parent=pen):
                sekil_sil(acar)
                pen.destroy()
                self.bildiris("Şəkil silindi", "ugur")
                if sonra:
                    sonra()

        Dugme(setir, "Şəkli dəyiş", deyis, "esas").pack(side="left")
        Dugme(setir, "Sil", sil, "qirmizi").pack(side="left", padx=8)
        Dugme(setir, "Bağla", pen.destroy, "ikinci").pack(side="left")
        pen.bind("<Escape>", lambda e: pen.destroy())

    def sekilleri_toplu_elave(self):
        """Adı '12-4.jpg' və ya 'bilet12_sual4.png' olan faylları bir dəfəyə əlavə edir."""
        yollar = filedialog.askopenfilenames(
            title="Şəkilləri seçin — fayl adı bilet və sual nömrəsini saxlamalıdır",
            filetypes=[("Şəkil faylları", "*.png *.gif *.jpg *.jpeg *.jfif *.bmp *.webp"),
                       ("Bütün fayllar", "*.*")])
        if not yollar:
            return
        elave = uygunsuz = xeta = 0
        for yol in yollar:
            acar = addan_acar(yol)
            if not acar:
                uygunsuz += 1
                continue
            ugur, _ = sekil_elave(acar, yol)
            if ugur:
                elave += 1
            else:
                xeta += 1
        mesaj = f"{elave} şəkil əlavə olundu"
        if uygunsuz:
            mesaj += f" · {uygunsuz} faylın adından bilet-sual oxunmadı"
        if xeta:
            mesaj += f" · {xeta} fayl açılmadı"
        self.bildiris(mesaj, "ugur" if elave else "xeta")
        self.ekran_sekiller()

    def ekran_sekiller(self, bilet=None):
        self.temizle("sekiller")
        if bilet is None:
            bilet = getattr(self, "sekil_bileti", 1)
        bilet = max(1, min(BILET_SAYI, int(bilet)))
        self.sekil_bileti = bilet
        mevcud = sekilli_suallar()
        bu_bilet = sum(1 for s in range(1, BILET_SUAL_SAYI + 1)
                       if f"{bilet}-{s}" in mevcud)

        sf = Kaydirilan(self.govde)
        sf.pack(fill="both", expand=True)
        p = tk.Frame(sf.ic, bg=BG)
        p.pack(fill="both", expand=True, padx=28, pady=24)

        ust = tk.Frame(p, bg=BG)
        ust.pack(fill="x")
        basliq(ust, "Şəkillər",
               f"Bazada {len(mevcud)} sual şəkli var · şəkillər sekiller/ qovluğunda "
               f"saxlanılır").pack(side="left")
        Dugme(ust, "Toplu əlavə et", self.sekilleri_toplu_elave, "ikinci").pack(
            side="right")

        if not PILLOW_VAR:
            tk.Label(p, text="Pillow kitabxanası qurulmayıb — yalnız PNG və GIF "
                             "əlavə etmək olar. JPG üçün:  pip install pillow",
                     bg="#3A2E12", fg=SARI, font=F_SMALL, anchor="w",
                     padx=12, pady=8).pack(fill="x", pady=(14, 0))

        # Bilet seçici
        secici = tk.Frame(p, bg=BG)
        secici.pack(fill="x", pady=(18, 10))
        Dugme(secici, "◂", lambda: self.ekran_sekiller(bilet - 1), "ikinci").pack(
            side="left")
        tk.Label(secici, text=f"Bilet {bilet:02d}", bg=BG, fg=TEXT,
                 font=(F_MONO[0], 18, "bold")).pack(side="left", padx=14)
        Dugme(secici, "▸", lambda: self.ekran_sekiller(bilet + 1), "ikinci").pack(
            side="left")

        self.sekil_bilet_deyisen = tk.StringVar(value=str(bilet))
        sp = tk.Spinbox(secici, from_=1, to=BILET_SAYI, width=5,
                        textvariable=self.sekil_bilet_deyisen, font=F_MONO,
                        bg=CARD_2, fg=TEXT, buttonbackground=CARD_2,
                        insertbackground=TEXT, relief="flat", justify="center",
                        highlightthickness=1, highlightbackground=LINE)
        sp.pack(side="left", padx=16, ipady=3)
        sp.bind("<Return>", lambda e: self.bilete_kec())
        Dugme(secici, "Get", self.bilete_kec, "ikinci").pack(side="left")
        tk.Label(secici, text=f"{bu_bilet} / {BILET_SUAL_SAYI} sualın şəkli var",
                 bg=BG, fg=MUTED, font=F_BODY).pack(side="right")

        # 20 sual xanası
        setka = tk.Frame(p, bg=BG)
        setka.pack(anchor="w")
        for s in range(1, BILET_SUAL_SAYI + 1):
            acar = f"{bilet}-{s}"
            var = acar in mevcud
            xana = tk.Frame(setka, bg=CARD, highlightbackground=YASIL if var else LINE,
                            highlightthickness=1, cursor="hand2", width=142, height=124)
            xana.grid(row=(s - 1) // 5, column=(s - 1) % 5, padx=5, pady=5)
            # Uşaqlar pack ilə yerləşdiyi üçün ölçünü pack_propagate saxlayır.
            xana.pack_propagate(False)

            kicik = sekil_yukle(sekil_yolu(acar), 132, 78) if var else None
            if kicik is not None:
                self._sekil_refleri.append(kicik)
                onizleme = tk.Label(xana, image=kicik, bg=CARD)
            else:
                onizleme = tk.Label(xana, text="＋" if not var else "?", bg=CARD,
                                    fg=MUTED if not var else QIRMIZI,
                                    font=(F_BODY[0], 22))
            onizleme.pack(expand=True)
            yazi = tk.Label(xana, text=f"Sual {s:02d}" + ("  ✓" if var else ""),
                            bg=CARD, fg=YASIL if var else MUTED, font=F_SMALL,
                            pady=6)
            yazi.pack(side="bottom")
            for w in (xana, onizleme, yazi):
                w.bind("<Button-1>",
                       lambda e, a=acar: self.sekil_idaresi(a, self.ekran_sekiller))

        tk.Label(p, text="Boş xanaya toxunub şəkil seçin · şəkli olan xanaya "
                         "toxunub baxın, dəyişin və ya silin.",
                 bg=BG, fg=MUTED, font=F_SMALL).pack(anchor="w", pady=(14, 0))
        tk.Label(p, text="Toplu əlavədə fayl adı bilet və sual nömrəsini saxlamalıdır: "
                         "12-4.jpg, bilet12_sual4.png",
                 bg=BG, fg=MUTED, font=F_SMALL).pack(anchor="w", pady=(2, 0))

    def bilete_kec(self):
        try:
            self.ekran_sekiller(int(self.sekil_bilet_deyisen.get()))
        except (ValueError, tk.TclError):
            self.bildiris("Bilet nömrəsi düzgün deyil.", "xeta")

    # ----------------------------------------------------------------- LOGLAR
    def ekran_loglar(self):
        self.temizle("loglar")
        st = umumi_statistika(self.baza)

        p = tk.Frame(self.govde, bg=BG)
        p.pack(fill="both", expand=True, padx=28, pady=24)

        ust = tk.Frame(p, bg=BG)
        ust.pack(fill="x")
        basliq(ust, "Loglar",
               f"{st['islenmis']} sual işlənib · {st['islenmemis']} sual hələ toxunulmayıb"
               ).pack(side="left")
        Dugme(ust, "Sıfırla", self.sifirla, "qirmizi").pack(side="right")
        Dugme(ust, "CSV-yə çıxar", self.csv_cixar, "ikinci").pack(side="right", padx=8)

        idare = tk.Frame(p, bg=BG)
        idare.pack(fill="x", pady=(18, 8))
        self.filtr = tk.StringVar(value="problemli")
        for deyer, e in (("problemli", "Ən zəif suallar"),
                         ("islenmis", "İşlənmiş suallar"),
                         ("nisanlar", "Nişanlılar"),
                         ("hamisi", "Bütün suallar")):
            d = tk.Label(idare, text=e, bg=CARD_2, fg=TEXT, font=F_SMALL,
                         padx=14, pady=7, cursor="hand2")
            d.pack(side="left", padx=(0, 8))
            d.bind("<Button-1>", lambda ev, v=deyer: self.filtr_dey(v))
            setattr(self, f"filtr_{deyer}", d)

        self.axtaris = tk.StringVar()
        qutu = tk.Frame(idare, bg=CARD_2, highlightbackground=LINE,
                        highlightthickness=1)
        qutu.pack(side="right")
        tk.Label(qutu, text="Bilet №", bg=CARD_2, fg=MUTED, font=F_SMALL).pack(
            side="left", padx=(10, 4), pady=6)
        giris = tk.Entry(qutu, textvariable=self.axtaris, font=F_SMALL, width=6,
                         bg=CARD_2, fg=TEXT, insertbackground=TEXT, relief="flat",
                         highlightthickness=0)
        giris.pack(side="left", padx=(0, 8))
        self.axtaris.trace_add("write", lambda *a: self.cedveli_doldur())

        cerceve = kart(p)
        cerceve.pack(fill="both", expand=True)
        sutunlar = ("bilet", "sual", "baxis", "duz", "sehv", "faiz", "ceki", "cavablar")
        basliqlar = ("Bilet", "Sual", "Baxış", "Düz", "Səhv", "Faiz", "Çəki",
                     "Verilən cavablar")
        enler = (60, 55, 65, 55, 60, 70, 70, 260)
        self.cedvel = ttk.Treeview(cerceve, columns=sutunlar, show="headings")
        for s, b, e in zip(sutunlar, basliqlar, enler):
            self.cedvel.heading(s, text=b, command=lambda x=s: self.sirala(x))
            self.cedvel.column(s, width=e, anchor="center" if s != "cavablar" else "w")
        cubuq = ttk.Scrollbar(cerceve, orient="vertical",
                              style="Dik.Vertical.TScrollbar",
                              command=self.cedvel.yview)
        self.cedvel.configure(yscrollcommand=cubuq.set)
        cubuq.pack(side="right", fill="y")
        self.cedvel.pack(fill="both", expand=True)
        self.cedvel.tag_configure("zeif", foreground="#F08A8A")
        self.cedvel.tag_configure("guclu", foreground="#7ED6A5")
        self.cedvel.bind("<Double-1>", self.cedvelden_bilet)

        tk.Label(p, text="Sətrə iki dəfə toxunsanız, həmin bilet açılır.",
                 bg=BG, fg=MUTED, font=F_SMALL).pack(anchor="w", pady=(8, 0))

        self.filtr_dey(self.filtr.get())

    def cedvelden_bilet(self, _=None):
        secim = self.cedvel.focus()
        if not secim:
            return
        deyerler = self.cedvel.item(secim, "values")
        try:
            self.bilet_basla(int(deyerler[0]))
        except (ValueError, IndexError):
            pass

    def filtr_dey(self, deyer):
        self.filtr.set(deyer)
        for v in ("problemli", "islenmis", "nisanlar", "hamisi"):
            d = getattr(self, f"filtr_{v}")
            secili = v == deyer
            d.config(bg=SARI if secili else CARD_2, fg=TUND if secili else TEXT)
        self.cedveli_doldur()

    def sirala(self, sutun):
        if self.sira_sutunu == sutun:
            self.sira_ters = not self.sira_ters
        else:
            self.sira_sutunu, self.sira_ters = sutun, True
        self.cedveli_doldur()

    def setirleri_hazirla(self):
        rejim = self.filtr.get()
        axtar = (self.axtaris.get() if self.axtaris else "").strip()
        setirler = []
        for acar, info in self.baza["loglar"].items():
            if rejim in ("problemli", "islenmis") and info["baxis"] == 0:
                continue
            if rejim == "problemli" and info["sehv"] == 0:
                continue
            if rejim == "nisanlar" and acar not in self.baza["nisanlar"]:
                continue
            b, s = acar.split("-")
            if axtar and not b.startswith(axtar):
                continue
            cem = info["duz"] + info["sehv"]
            setirler.append({
                "bilet": int(b), "sual": int(s), "baxis": info["baxis"],
                "duz": info["duz"], "sehv": info["sehv"],
                "faiz": (info["duz"] / cem * 100) if cem else 0.0,
                "ceki": self.baza["cekiler"].get(acar, 1.0),
                "cavablar": " ".join(str(c) for c in info["verilen_cavablar"][-14:]),
            })
        acar_f = (lambda r: r[self.sira_sutunu]) if self.sira_sutunu != "cavablar" \
            else (lambda r: len(r["cavablar"]))
        setirler.sort(key=acar_f, reverse=self.sira_ters)
        return setirler

    def cedveli_doldur(self):
        self.cedvel.delete(*self.cedvel.get_children())
        setirler = self.setirleri_hazirla()
        for r in setirler[:800]:
            teq = "zeif" if r["ceki"] > 1.2 else "guclu" if r["ceki"] < 0.9 else ""
            self.cedvel.insert("", "end", tags=(teq,), values=(
                r["bilet"], r["sual"], r["baxis"], r["duz"], r["sehv"],
                f"{r['faiz']:.0f}%", f"{r['ceki']:.2f}", r["cavablar"]))

        if not setirler:
            mesaj = {"problemli": "Səhv etdiyiniz sual yoxdur — test işləyəndə burada görünəcək.",
                     "islenmis": "Hələ heç bir sual işlənməyib.",
                     "nisanlar": "Nişanlı sual yoxdur. Test zamanı ☆ düyməsini basın.",
                     "hamisi": "Baza boşdur."}[self.filtr.get()]
            self.cedvel.insert("", "end", values=("", "", "", "", "", "", "", mesaj))

    def csv_cixar(self):
        setirler = self.setirleri_hazirla()
        if not setirler:
            self.bildiris("Çıxarılacaq sətir yoxdur.", "xeta")
            return
        try:
            with open(CSV_FAYLI, "w", encoding="utf-8-sig", newline="") as f:
                yazici = csv.writer(f)
                yazici.writerow(["Bilet", "Sual", "Baxış", "Düz", "Səhv", "Faiz",
                                 "Çəki", "Verilən cavablar"])
                for r in setirler:
                    yazici.writerow([r["bilet"], r["sual"], r["baxis"], r["duz"],
                                     r["sehv"], f"{r['faiz']:.0f}", f"{r['ceki']:.2f}",
                                     r["cavablar"]])
            self.bildiris(f"{len(setirler)} sətir yazıldı: imtahan_loglari.csv", "ugur")
        except OSError:
            self.bildiris("Fayl yazıla bilmədi.", "xeta")

    def sifirla(self):
        if not messagebox.askyesno(
                "Statistikanı sıfırla",
                "Bütün loglar, çəkilər və nişanlar silinəcək.\n"
                "Köhnə fayl imtahan_datasi.json.ehtiyat adı ilə saxlanılacaq.\n"
                "Davam edilsin?"):
            return
        if os.path.exists(DATA_FAYLI):
            try:
                shutil.copy(DATA_FAYLI, DATA_FAYLI + ".ehtiyat")
            except OSError:
                pass
        self.baza = bos_baza()
        self.ayar = self.baza["ayarlar"]
        datalari_yadda_saxla(self.baza)
        self.ekran_loglar()
        self.bildiris("Statistika sıfırlandı, ehtiyat nüsxə saxlanıldı.", "ugur")

    # ------------------------------------------------------------ STATİSTİKA
    def ekran_statistika(self):
        self.temizle("statistika")
        st = umumi_statistika(self.baza)
        sessiyalar = self.baza["sessiyalar"][-20:]

        sf = Kaydirilan(self.govde)
        sf.pack(fill="both", expand=True)
        p = tk.Frame(sf.ic, bg=BG)
        p.pack(fill="both", expand=True, padx=28, pady=24)

        basliq(p, "Statistika",
               f"{len(self.baza['sessiyalar'])} test tamamlanıb · "
               f"ardıcıl {seriya_hesabla(self.baza)} gün məşq").pack(fill="x")
        tk.Label(p, text="Bilet faizi hər sualın son cavabına görə hesablanır — "
                         "səhv işlədiyiniz sualı sonra düz işləsəniz, faiz qalxır.",
                 bg=BG, fg=MUTED, font=F_SMALL, justify="left").pack(anchor="w",
                                                                     pady=(8, 0))

        k = kart(p)
        k.pack(fill="x", pady=(18, 0))
        etiket(k, "Son testlərin faizi").pack(anchor="w", padx=20, pady=(16, 4))
        self.qrafik = tk.Canvas(k, bg=CARD, height=180, highlightthickness=0)
        self.qrafik.pack(fill="x", padx=20, pady=(0, 16))
        self.qrafik_data = sessiyalar
        self.qrafik.bind("<Configure>", lambda e: self.qrafik_ciz())

        # Ən zəif və ən güclü biletlər — hər sualın son cavabına görə
        stat = bilet_statistikasi(self.baza)
        islenmis = [(b, d) for b, d in stat.items() if d["islenmis"] >= BILET_MIN_SUAL]
        # Bərabər faizdə çox sual işlənmiş bilet daha etibarlıdır.
        islenmis.sort(key=lambda x: (x[1]["faiz"], -x[1]["islenmis"]))
        zeif = islenmis[:5]
        zeif_nomreler = {b for b, _ in zeif}
        guclu = [x for x in reversed(islenmis) if x[0] not in zeif_nomreler][:5]

        setir = tk.Frame(p, bg=BG)
        setir.pack(fill="x", pady=(14, 0))
        for ad, siyahi, reng in (("Ən zəif biletlər", zeif, QIRMIZI),
                                 ("Ən güclü biletlər", guclu, YASIL)):
            q = kart(setir)
            q.pack(side="left", fill="both", expand=True, padx=(0, 10))
            tk.Label(q, text=ad, bg=CARD, fg=TEXT, font=F_H2).pack(
                anchor="w", padx=20, pady=(16, 8))
            if not siyahi:
                tk.Label(q, text=f"Ən azı {BILET_MIN_SUAL} sualı işlənmiş "
                                 f"başqa bilet yoxdur.",
                         bg=CARD, fg=MUTED, font=F_SMALL).pack(anchor="w",
                                                               padx=20, pady=(0, 16))
                continue
            for b, d in siyahi:
                s = tk.Frame(q, bg=CARD)
                s.pack(fill="x", padx=20, pady=2)
                tk.Label(s, text=f"Bilet {b:02d}", bg=CARD, fg=TEXT,
                         font=F_MONO).pack(side="left")
                tk.Label(s, text=f"{d['faiz']:.0f}%", bg=CARD, fg=reng,
                         font=F_MONO).pack(side="right")
                tk.Label(s, text=f"{d['duz']}/{d['islenmis']} sual", bg=CARD,
                         fg=MUTED, font=F_SMALL).pack(side="right", padx=10)
            tk.Frame(q, bg=CARD, height=12).pack()

        # Son sessiyalar siyahısı
        k2 = kart(p)
        k2.pack(fill="both", expand=True, pady=(14, 0))
        tk.Label(k2, text="Son testlər", bg=CARD, fg=TEXT, font=F_H2).pack(
            anchor="w", padx=20, pady=(16, 8))
        if not self.baza["sessiyalar"]:
            tk.Label(k2, text="Hələ test tamamlanmayıb.", bg=CARD, fg=MUTED,
                     font=F_BODY).pack(anchor="w", padx=20, pady=(0, 16))
        else:
            for s in reversed(self.baza["sessiyalar"][-12:]):
                cem = s["duz"] + s["sehv"]
                faiz = (s["duz"] / cem * 100) if cem else 0
                setir = tk.Frame(k2, bg=CARD)
                setir.pack(fill="x", padx=20, pady=3)
                tk.Label(setir, text=s["tarix"], bg=CARD, fg=MUTED,
                         font=F_SMALL).pack(side="left")
                tk.Label(setir, text=s["rejim"], bg=CARD, fg=TEXT,
                         font=F_BODY).pack(side="left", padx=14)
                tk.Label(setir, text=f"{faiz:.0f}%", bg=CARD, fg=faiz_rengi(faiz),
                         font=F_MONO).pack(side="right")
                tk.Label(setir, text=f"{cem} sual · {vaxt_formati(s['saniye'])}",
                         bg=CARD, fg=MUTED, font=F_SMALL).pack(side="right", padx=12)
            tk.Frame(k2, bg=CARD, height=12).pack()

        tk.Label(p, text=f"Hazırkı səviyyə: işlənmiş {st['islenmis']} sualdan "
                         f"{st['son_duz']}-ni düz bilirsiniz ({st['son_faiz']:.1f}%)",
                 bg=BG, fg=TEXT, font=F_BODY).pack(anchor="w", pady=(14, 0))
        tk.Label(p, text=f"Bütün cavablar üzrə dəqiqlik: {st['duz']} doğru, "
                         f"{st['sehv']} səhv, {st['faiz']:.1f}%",
                 bg=BG, fg=MUTED, font=F_SMALL).pack(anchor="w", pady=(2, 0))

    def qrafik_ciz(self):
        c = self.qrafik
        c.delete("all")
        en = c.winfo_width()
        boy = int(c["height"])
        alt_bosluq, ust_bosluq, sol = 24, 16, 36
        h = boy - alt_bosluq - ust_bosluq

        for faiz, reng in ((50, LINE), (80, "#2F4A3A")):
            y = ust_bosluq + h * (1 - faiz / 100)
            c.create_line(sol, y, en, y, fill=reng, dash=(3, 4))
            c.create_text(sol - 6, y, text=f"{faiz}%", fill=MUTED,
                          anchor="e", font=F_SMALL)

        data = self.qrafik_data
        if not data:
            c.create_text(en / 2, boy / 2, text="Test tamamladıqca burada qrafik görünəcək.",
                          fill=MUTED, font=F_BODY)
            return

        sahe = max(60, en - sol)
        addim = sahe / len(data)
        genislik = min(34, addim * 0.6)
        for i, s in enumerate(data):
            cem = s["duz"] + s["sehv"]
            faiz = (s["duz"] / cem * 100) if cem else 0
            x = sol + addim * i + addim / 2
            y = ust_bosluq + h * (1 - faiz / 100)
            c.create_rectangle(x - genislik / 2, y, x + genislik / 2,
                               ust_bosluq + h, fill=faiz_rengi(faiz), width=0)
            c.create_text(x, y - 9, text=f"{faiz:.0f}", fill=MUTED, font=F_SMALL)
            c.create_text(x, boy - 8, text=s["tarix"][5:10], fill=MUTED,
                          font=(F_SMALL[0], 7))


if __name__ == "__main__":
    Tetbiq().mainloop()
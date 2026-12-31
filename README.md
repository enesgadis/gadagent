# GADAgent-Gate — Git Hooks (`pre-commit` / `post-commit` / `pre-push`) & Açık PR Birleşik Yetki Kontrol Kapısı

**Ders:** YZM-A615 · Dr. Nurettin Şenyer  
**Öğrenci:** Enes Gadiş  
**Yol / Dikey:** Kırmızı Hap [B] · Dikey #3 (Çoklu Ajan Kodlama Çakışma & Maliyet Motoru)  
**Canlı 6-Senaryolu Demo Deposu:** `https://github.com/enesgadis/gadagent-demo`  
**Depodaki Teslim Belgeleri:** [`Enes Gadiş GADAgent Proje Sunumu.pptx` (Doğrudan İndir)](https://github.com/enesgadis/gadagent/raw/main/Enes%20Gadi%C5%9F%20GADAgent%20Proje%20Sunumu.pptx) · [`faz2/eval_faz2_report.json`](faz2/eval_faz2_report.json) · [`faz2/eval_faz2_logs.jsonl`](faz2/eval_faz2_logs.jsonl) (40 koşu logu) · [`faz2/eval_final_pr_pairs_report.json`](faz2/eval_final_pr_pairs_report.json)

---

## 1. Projenin Çözdüğü Problem ve Kısa Mimari

### Çözdüğü Problem: Ortak Sahip Eksikliği ve Birleşik Yetki Açığı
Aynı kod deposunda farklı geliştiricilerin ortak bir üst orkestratör olmadan farklı kodlama ajanlarıyla (Cursor, Claude Code, Antigravity) paralel Pull Request (PR) açtığı durumda kritik bir kör nokta doğar: **her biri tek başına güvenli görünen, birim testlerini geçen, Git `merge-tree` çakışması üretmeyen ve klasik AST parametre kontrolünden sıfır uyarıyla geçen iki değişiklik, birleştiğinde canlı yetki açığı (compositional authorization bypass) yaratabilir.**

- **Uç Vaka (Ayşe / Mehmet):** `main` dalında `require_admin(user)` yetkisiz kullanıcıda `ForbiddenError` fırlatmaktadır. **PR #2 (Ayşe)** fonksiyonu `True/False` döndürecek şekilde sadeleştirip eski çağrıları günceller (tek başına **PASS**). Aynı anda **Mehmet**, kendi dalında eski davranışa güvenerek dönüş değerini kontrol etmeden `require_admin(user)` çağıran `delete_customer` uç noktasını yazar (tek başına **PASS**). İki değişiklik birleştiğinde sıradan (admin olmayan) herhangi bir kullanıcı müşteri silebilir.

### 4 Katmanlı Kısa Mimari
**GADAgent-Gate**, kod üreten bir ajan değil; doğrudan geliştiricinin **`git commit` / `git push`** kancasında (Git Hooks) ve Tech Lead inceleme kokpitinde çalışan 4 katmanlı bir karar kapısıdır:
1. **System 1 Karar Modeli (`jev_harness.py`):** Google Gemini Decisions API (`gemini-decision-1`, `POST /v1beta/decisions`, `output_tokens: 0`). Kaynak kodunu dışarı göndermeden yapısal metadata üzerinden refleks hızında (**medyan 492.1 ms**) kalibreli `noul`, `choice` ve `score` olasılıkları döndürür; belirsizlikte `other_none` ile fail-closed durur.
2. **Deterministik Git `merge-tree` + Davranışsal AST + Yazılım TRIZ (`faz2/git_ast_engine.py`, `triz_engine.py`):** `raise → return` yetki kırılmalarını, iç yetki koruyucu silinmelerini ve çapraz-dosya imza kırılmalarını yakalar. Aynı dosyadaki ayrık fonksiyonları **TRIZ #1 Bölümleme** ile paralel yürütmeye açar; kapı durduğunda **Yazılım & Güvenlik 39×39 TRIZ Matrisi** (ISO/IEC 25010, Rea 2001/2002, Mann & Dewulf 2005 — **İlke #2 Ayırma**: `require_admin` + `is_admin`) üzerinden somut mimari düzeltme üretir.
3. **Birincil GitHub Issues / Stack Overflow & İkincil Canlı EPO OPS Patent Taraması (`faz2/patent_scanner.py`, `faz2/patent_mcp_server.py`):** Yazılım dikeyinde birincil kanıt olarak GitHub Issues / Stack Overflow, ikincil kanıt olarak resmi EPO OPS v3.2 patent API'si (`US12831543B1`, `US20260397608A1`) kullanılır.
4. **Git Hooks (`pre-commit` / `post-commit` / `pre-push`), Tech Lead Web/Masaüstü IDE & GitHub Actions (`gadagent.py`, `faz2/hitl_interface.py`, `.github/workflows/gadagent-gate.yml`):** Geliştirici `git commit` attığında `HEAD`'e dokunmadan staged kodun anlık görüntüsünü alır, `main` ve bekleyen tüm açık PR'larla karşılaştırır, çakışan PR'ı bildirip commit'i durdurur (`exit 2`).

**En Yakın Rakip Merget (`merget.ai`) ile Fark:** *Merget PR'ları sıralayıp ardışık CI testiyle birleştirirken, GADAgent-Gate tek başına testleri geçen iki PR'ın birleşince doğuracağı yetki ve davranışsal sözleşme kırılmasını daha `git commit` / `git push` anında davranışsal AST + `gemini-decision-1` + TRIZ #2 ile yakalayıp somut düzeltme önerisiyle durdurur.*

---

## 2. Sıfırdan Kurulum ve Çalıştırma Komutları

### Seçenek A — Windows Tek Tık Kurulum (`GADAgentGate_Setup.exe` · Python Gerektirmez)
Python veya terminal komutu kullanmadan doğrudan masaüstü uygulaması olarak kurup girmek için:
1. **[GADAgentGate_Setup.exe İndir (26 MB)](https://github.com/enesgadis/gadagent/raw/main/installer/GADAgentGate_Setup.exe)** bağlantısına tıklayın *(veya depodaki [`installer/GADAgentGate_Setup.exe`](installer/GADAgentGate_Setup.exe) sayfasından **Download raw file** düğmesine basın)* ve dosyayı çalıştırın *(Windows SmartScreen uyarısı çıkarsa **Ek bilgi → Yine de çalıştır** seçin; bilgisayarda yalnızca **Git** kurulu olması yeterlidir)*.
2. Açılan kurulum sihirbazında **`Kur ve Başlat`** düğmesine basın *(isteğe bağlı olarak kendi `GEMINI_API_KEY` anahtarınızı girebilirsiniz; boş bırakırsanız yerel deterministik modda hemen açılır, geliştirici anahtarı gömülü değildir)*.
3. Masaüstüne **`GADAgent-Gate`** kısayolu oluşturulur ve uygulama 5 hazır senaryoyla + **`GitHub Çek`** özelliğiyle doğrudan açılır.

### Seçenek B — Kaynak Koddan Sıfırdan Kurulum (`CLI` + `Git Hook` + `Web IDE`)
> **Önkoşullar:** **Python 3.11+** ve **Git**.  
> Çekirdek CLI, Git Hooks, Web IDE ve tüm demolar **yalnızca Python standart kütüphanesiyle (`stdlib`)** çalışır; zorunlu `pip install` adımı yoktur. (Sıfırdan kendi bilgisayarınızda `GADAgentGate_Setup.exe` derlemek isterseniz PowerShell'de `./build_exe.ps1` çalıştırmanız yeterlidir.)

```bash
# 1) Depoyu temiz bir klasöre klonlayın
git clone https://github.com/enesgadis/gadagent.git
cd gadagent

# 2) Ortam değişkeni şablonunu kopyalayın (isteğe bağlı: anahtarsız da fallback modda çalışır)
cp .env.example .env
# Windows PowerShell için: Copy-Item .env.example .env
# Canlı gemini-decision-1 için .env içine ücretsiz GEMINI_API_KEY değerinizi yazabilirsiniz.

# 3) Canlı Git Hook (pre-commit) + 3 Bekleyen Açık PR demosunu çalıştırın
python faz2/demo_git_hook_pr_check.py

# 4) Tech Lead Web / IDE Kokpitini başlatın (5 hazır demo senaryosunu ilk açılışta otomatik kurar)
python faz2/hitl_interface.py --web --port 8765
```
Tarayıcıda **`http://127.0.0.1:8765`** adresini açın.

---

## 3. `.env.example` Dosyası ve Gerekli Değişkenler

Depo kökünde [`.env.example`](.env.example) dosyası yer almaktadır (`.env` dosyası `.gitignore` ile korunur):

| Değişken | Zorunluluk | Açıklama |
|---|---|---|
| `GEMINI_API_KEY` | **Önerilen** *(Yoksa deterministik fallback çalışır)* | Google AI Studio ücretsiz API anahtarı (`https://aistudio.google.com/apikey`). Canlı `gemini-decision-1` (`output_tokens: 0`) karar çağrıları için kullanılır. |
| `EPO_CONSUMER_KEY` | İsteğe bağlı | Avrupa Patent Ofisi (EPO OPS v3.2) OAuth2 anahtarı. Boşsa yerel doğrulanmış CPC önbelleği + canlı GitHub/Stack Overflow kullanılır. |
| `EPO_CONSUMER_SECRET` | İsteğe bağlı | EPO OPS v3.2 gizli anahtarı. |
| `GITHUB_TOKEN` | İsteğe bağlı | `gadagent.py pr-check` veya `github-gate` içinde özel (private) GitHub PR'larını okumak ve PR yorumu yazmak için kullanılır. |

---

## 4. Demo Bilgileri ve 5 Dakikada Denenebilecek Test Senaryosu

- **Demo Kullanıcı Adı / Şifre:** **Giriş (login) veya şifre yoktur.** Araç doğrudan yerel terminalde (`gadagent.py`) ve yerel Tech Lead Web IDE arayüzünde (`http://127.0.0.1:8765`) tam yetkiyle açılır.
- **Canlı Test Edilebilir Açık GitHub Demo Deposu:** `https://github.com/enesgadis/gadagent-demo` (6 izole çoklu-ajan PR senaryosu ve `HATA_ACIKLAMASI.md` rehberleri içerir).

### 5 Dakikada Uçtan Uca Deneme Senaryosu
1. **Dakika 1–2 — Gerçek `git commit` Hook Engelleme ve Onay (`CLI`):**
   ```bash
   python faz2/demo_git_hook_pr_check.py
   ```
   - **Gözlenecek:** Betik temiz bir Git deposu ve bekleyen **3 açık PR** (`PR #1`, `PR #2`, `PR #3`) kurar, `.git/hooks/pre-commit` kancasını yerleştirir.
   - **Test A:** Dönüş değeri kontrol edilmeyen `require_admin(user)` koduyla gerçek `git commit` çalıştırılır → Hook `main` ile sorun olmadığını, ancak **2 nolu PR** ile birleşince yetki açığı doğacağını raporlar, **TRIZ #2 Ayırma** çözümünü önerir ve **`git commit` işlemini iptal eder (`exit != 0`)**.
   - **Test B:** Yetki kontrolü eklendikten sonra tekrar `git commit` çalıştırılır → 3/3 PR temiz geçer ve **`git commit` onaylanır (`exit = 0`)**.
2. **Dakika 3–5 — Tech Lead Web IDE ve Canlı GitHub Repo Çekme (`UI`):**
   ```bash
   python faz2/hitl_interface.py --web --port 8765
   ```
   - Tarayıcıda `http://127.0.0.1:8765` adresini açın.
   - Üst çubuktaki kutuya **`enesgadis/gadagent-demo`** yazıp **`GitHub Çek`** düğmesine basın.
   - Solda `01_ayse_mehmet_yetki_acigi` klasöründen `HATA_ACIKLAMASI.md` dosyasını açın; sağ panelde aday dal olarak **`cand-s1/mehmet-delete-customer`** seçip **`Tara`** düğmesine basın → Turuncu **`HITL_TECH_LEAD_REQUIRED`** kararı, `customers.py:6` kanıtı, TRIZ #2 ilkesi ve GitHub/EPO kaynak rozetleri görünür.
   - Ardından **`cand-s2/mehmet-delete-customer`** (TRIZ #2 uygulanmış dal) seçip **`Tara`** deyin → Yeşil **`AUTO_ROUTE_PARALLEL_SMALL_MODEL`** onayı ve ~%99.9 maliyet tasarrufu görünür.
   - Alt paneldeki **`TRIZ Matrisi`** ve **`Eval Kartı`** sekmelerinden 39×39 ısı haritasını ve 40 koşuluk radar grafiğini inceleyin.

---

## 5. Test Adımları, Beklenen Sonuçlar ve Kırmızı Hap Eval Kayıtları

| Komut | Ne Yapar? | Beklenen Sonuç |
|---|---|---|
| `python faz2/demo_git_hook_pr_check.py` | Gerçek `.git/hooks/pre-commit` + 3 açık PR testi | Test A: `git commit` engellenir (`PR #2` yakalanır); Test B: `git commit` geçer (`exit 0`). |
| `python faz2/demo_ayse_mehmet.py` | Ayşe/Mehmet ayrı testler → birleşik exploit → kapı engeli | Ayrı ayrı PASS; birleşince sıradan kullanıcı `cust-42` siler; kapı `HITL_TECH_LEAD_REQUIRED` ile durdurur. |
| `python gadagent.py install-hook <repo>` | Hedef depoya `pre-commit` ve `pre-push` hook kurar | `.git/hooks/pre-commit` ve `.git/hooks/pre-push` oluşturulur (`--hook post-commit` de desteklenir). |
| `python faz2/eval_faz2.py` | **Kırmızı Hap Zorunlu 40 Koşu System 1 Eval** (10 senaryo × 4 varyant) | Canlı `gemini-decision-1` ile **Bileşik Skor `0.9614 / 1.0000`**, `OrderBias 0.0000`, `ECE 0.0496`, `Rejection 1.0000`, `Injection 1.0000`, `output_tokens: 0`. |
| `python faz2/eval_final_pr_pairs.py` | 16 PR çifti × 3 yöntem (Klasik AST, Tekil İnceleme, GADAgent-Gate) | GADAgent-Gate **Recall `%100.0` (8/8)**, **FPR `%0.0` (`≤ %10`)**, `F1 1.0000` (Klasik AST ve Tekil Review `%0` Recall). |

**Depodaki Kırmızı Hap Eval Dosyaları:**
- 40 koşu ham JSONL logları (tam 40 satır): [`faz2/eval_faz2_logs.jsonl`](faz2/eval_faz2_logs.jsonl)
- 40 koşu özet metrik raporu: [`faz2/eval_faz2_report.json`](faz2/eval_faz2_report.json)
- 16 PR çifti 3-yöntem kıyaslama raporu (*ön bulgu*): [`faz2/eval_final_pr_pairs_report.json`](faz2/eval_final_pr_pairs_report.json)

---

## 6. Bilinen Eksikler ve Sınırlar (Şeffaf Mühendislik Notu)

1. **Davranışsal AST Analizi Şu An Yalnızca Python (`.py`) Dosyalarını Kapsar:** Git `merge-tree` 3-yönlü çakışma kontrolü dil bağımsız çalışsa da (JS/TS/Go/C# dahil), `raise → return` yetki dönüşümü ve fonksiyon çağrı-grafiği analizi Python `ast` modülü üzerine kuruludur; TypeScript/Java/Go için Tree-sitter adaptörü henüz eklenmemiştir.
2. **Dolaylı / Çok-Katmanlı Framework Dekoratör Zincirleri:** Doğrudan fonksiyon çağrıları ve iç yetki koruyucu kaldırmaları yakalanmaktadır; ancak FastAPI `Depends(...)` veya Django middleware gibi çok adımlı dolaylı bağımlılık enjeksiyonu zincirlerinde yanlış negatif (false negative) oluşabilir.
3. **TRIZ 39×39 Matrisi Seyrek (`185 / 1521` Hücre Dolu):** Yalnızca literatürde ve yazılım çelişki dikeyinde karşılığı doğrulanmış 185 hücre doldurulmuştur; boş bir hücre seçildiğinde sistem uydurma ilke üretmez, açıkça boş hücre uyarısı verir.
4. **16 PR Çifti Kıyaslaması Kontrollü "Ön Bulgu"dur:** 8 açık doğuran + 8 güvenli PR çifti kontrollü deney setidir; açık kaynak GitHub projelerinden toplanmış 100+ vahşi (in-the-wild) PR çifti üzerinde geniş ölçekli validasyon gelecek çalışmadır.
5. **Yaşanan ve Çözülen Gerçek Hata (`score` Yanıt Ayrıştırması `%37.5 → %0.0` FPR):** İlk `gemini-decision-1` entegrasyonunda `score` tipi sorunun da `probabilities` alanı döndürmesi yüzünden normalizasyon katmanımız yanıtı yanlışlıkla `choice` dalına düşürüp şiddeti sabit `5.0` saymış ve güvenli çiftlerde `%37.5` yanlış alarm üretmişti (`jev_harness.py` içinde `qtype == "score"` önceliği düzeltilerek `%0.0` FPR değerine indirildi).

---

## 7. Klasör ve Dosya Haritası

```text
gadagent/
├── README.md                          # Kurulum, mimari, .env, test ve bilinen sınırlar
├── .env.example                       # Gizli anahtar içermeyen ortam değişkeni şablonu
├── gadagent.py                        # Ana CLI: pr-check, install-hook, check, ast, enforce, github-gate
├── jev_harness.py                     # System 1 (gemini-decision-1, out=0) istemcisi ve güvenlik eşikleri
├── triz_engine.py                     # Yazılım & Güvenlik 39x39 TRIZ matrisi ve 40 buluşçu ilke
├── Enes Gadiş GADAgent Proje Sunumu.pptx # 18 slaytlık görselli final sunumu (EXE, Git Hook, TRIZ & Eval)
├── installer/GADAgentGate_Setup.exe   # Windows tek tık kurulum sihirbazı (anahtar gömülü değildir)
├── .github/workflows/gadagent-gate.yml# GitHub Actions PR ön-kontrol iş akışı
└── faz2/
    ├── git_ast_engine.py              # Git merge-tree + davranışsal/imza Python AST motoru
    ├── repo_preflight_pipeline.py     # Birleşik depo tarama ve $/task maliyet hattı
    ├── demo_git_hook_pr_check.py      # Canlı Git pre-commit hook + 3 açık PR demosu
    ├── demo_ayse_mehmet.py            # Ayşe/Mehmet 3 adımlı canlı exploit & kapı demosu
    ├── hitl_interface.py              # Tech Lead Web/Masaüstü IDE kokpiti
    ├── patent_scanner.py              # GitHub Issues / Stack Overflow + EPO OPS v3.2 tarayıcı
    ├── patent_mcp_server.py           # 4 araçlı stdio MCP sunucusu
    ├── build_scenarios.py             # 5 yerel izole Git senaryo üreticisi
    ├── eval_faz2.py                   # 40 koşuluk System 1 eval koşucusu
    ├── eval_faz2_logs.jsonl           # 40 koşuluk ham System 1 JSONL logları
    ├── eval_faz2_report.json          # 40 koşuluk System 1 metrik özeti (0.9614)
    ├── eval_final_pr_pairs.py         # 16 PR çifti x 3 yöntem kıyaslama betiği
    └── eval_final_pr_pairs_report.json# 16 PR çifti kıyaslama sonuçları
```

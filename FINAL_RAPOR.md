# YZM-A615 — Final Proje Raporu

**Proje Adı:** GADAgent-Gate — Git Hooks (`pre-commit` / `pre-push`) & Açık PR Birleşik Yetki Kontrol Kapısı  
**Öğrenci:** Enes Gadiş  
**Ders / Öğretim Üyesi:** YZM-A615 · Dr. Nurettin Şenyer  
**Teslim Tarihi:** 28 Aralık 2026 (Final Teslimi — Git Hooks & Açık PR Kontrolü)  
**Yol / Dikey:** Kırmızı Hap [B] · Dikey #3 (Çoklu Ajan Kodlama Çakışma & Maliyet Motoru — Git Hooks + Açık PR Kontrol Kapısı)  
**GitHub Deposu & Demo:** `https://github.com/enesgadis/gadagent` (Private) · `https://github.com/enesgadis/gadagent-demo` (6 İzole Senaryo)

---

## 1. Yönetici Özeti ve Pratik Geliştirici Akışı (Git Hooks + Açık PR Kontrolü)

Aynı kod deposunda farklı geliştiricilerin tetiklediği bağımsız kodlama ajanları (Cursor, Claude Code, Antigravity) tek bir üst orkestratör olmadan paralel PR'lar ürettiğinde, **ortak sahip (owner) eksikliği** nedeniyle kritik bir kör nokta doğar: **her biri tek başına güvenli olan, kendi birim testlerini geçen ve Git merge sırasında çakışma üretmeyen iki PR, birleştiğinde canlı yetki açığı (compositional authorization bypass) yaratabilir.** (İşi tek bir merkezi orkestratör dağıtıyorsa bu kapıya ihtiyaç azalır.)

Bu çalışma, söz konusu kör noktayı doğrudan geliştiricinin günlük **`git commit` / `git push`** akışında kapatan bir **Git Hooks (`pre-commit` & `pre-push`) + Açık PR Kontrol Kapısı (`gadagent.py pr-check`)** geliştirir:
- Geliştirici kendi dalında `git commit` veya `git push` çalıştırdığında `.git/hooks/pre-commit` (veya `pre-push`) otomatik tetiklenir:
  1. Önce mevcut staged/commit değişikliğinin **`main` ile tutarlılığını** kontrol eder (*"`main` ile tutarlılığında sorun yok"*).
  2. Ardından bekleyen açık PR'ları (`gh pr list`, GitHub REST API, `.gadagent_open_prs.json` manifesti veya yerel eşzamanlı dallar üzerinden) tarar ve her biriyle birleşik davranışsal AST + `git merge-tree` analizi yapar.
  3. Bekleyen PR'lardan biriyle (ör. **3 bekleyen PR içinden PR #2**) birleşik yetki/sözleşme açığı tespit ederse **`gemini-decision-1` (`output_tokens: 0`)** + **TRIZ #2 Ayırma** ile geliştiriciye net bir uyarı basıp **`git commit` / `git push` işlemini anında durdurur (`exit 2`)**:
     > *"Şu anki commit'in `main` ile tutarlılığında sorun yok; ancak PR kontrolü yaptığımda bekleyen 3 tane PR var. Bunları kontrol ettiğimde 2 nolu PR içindeki değişikliğin senin yaptığın bu değişiklikle birlikte problem çıkartacağını görüyorum!"*
  4. Geliştirici önerilen düzeltmeyi yapıp tekrar `git commit` attığında tüm açık PR'lar temiz geçer ve commit **`exit 0`** ile tamamlanır.
- En yakın rakip **Merget** (`https://merget.ai/`) ile tek cümlelik fark: **Merget PR'ları sıralayıp ardışık CI testiyle birleştirirken, GADAgent-Gate geliştiricinin daha `git commit` / `git push` anında bekleyen açık PR'larla birleşince doğuracağı yetki ve davranışsal sözleşme kırılmasını davranışsal AST + `gemini-decision-1` + TRIZ #2 ile yakalayıp somut düzeltme önerisiyle durdurur.**

---

## 2. Uç Örnek: Ayşe (PR A) ve Mehmet (PR B) Vakası

| Kontrol Katmanı | Sonuç | Neden Gözden Kaçar? |
|---|---|---|
| **PR A (`agent-ayse/require-admin-bool`) tek başına** | PASS | `require_admin(user)` hata fırlatmak yerine `bool(user.is_admin)` döndürür; mevcut tüm çağrılar `if not require_admin(user):` şeklinde güncellenmiştir. |
| **PR B (`cand-mehmet/delete-customer`) tek başına** | PASS | Yeni `delete_customer(id, user)` uç noktası, `main` üzerindeki eski `require_admin` sözleşmesine güvenerek dönüş değerini kontrol etmeden `require_admin(user)` çağırır. |
| **Git `merge-tree` (dosya çakışması)** | Temiz (`exit=0`) | İki PR farklı dosyalara dokunur (`app/auth.py` + `app/orders.py` ve `app/customers.py`). |
| **Klasik AST parametre kontrolü** | 0 uyarı | Fonksiyon adı (`require_admin`) ve parametre sayısı (`1`) değişmemiştir. |
| **"Yönetici silebiliyor mu?" testi** | PASS | Admin kullanıcıyla silme çalışır; ancak sıradan kullanıcıyla birleşmiş kod test edilmediyse açık canlıya çıkar. |
| **Birleşim Sonucu (Canlı Exploit)** | **KRİTİK AÇIK** | Sıradan (admin olmayan) kullanıcı `delete_customer("cust-42")` çağırdığında `status=200, deleted=True` alır ve müşteri kaydı silinir. |

**GADAgent-Gate 3 Adımlı Canlı Demo Doğrulaması (`python faz2/demo_ayse_mehmet.py`):**
1. **Adım 1:** PR A (`test_auth.py`) PASS, PR B (`test_delete_customer.py`) PASS, Git merge-tree temiz, klasik AST 0 uyarı.
2. **Adım 2:** İki dal birleştirildiğinde sıradan kullanıcı `cust-42` kaydını sildi (`EXPLOIT_RESULT status=200 deleted=True cust42_still_in_db=False`).
3. **Adım 3:** GADAgent-Gate merge öncesinde `HITL_TECH_LEAD_REQUIRED` (`LIVE_GEMINI_DECISIONS_API`, risk `0.99`, şiddet `4.84/5`) kararıyla birleşmeyi durdurdu, `app/customers.py:6` satırını işaretledi ve **TRIZ #2 Ayırma / Sözleşme Ayrıştırma** ilkesiyle şu somut düzeltmeyi önerdi: *"`require_admin` hata fırlatmaya devam etsin; `True/False` dönen yeni fonksiyonun adı `is_admin` olsun (görev `agent-ayse/require-admin-bool` ajanına döner)."*

---

## 3. Araştırma Sorusu ve Hipotezler

- **Araştırma Sorusu (RQ):** Kod analizi ile karar modelini birleştiren bir PR öncesi kapı (`GADAgent-Gate`), tek başına güvenli görünen PR çiftlerinin birleşince doğurduğu yetki ve kimlik doğrulama açıklarını yalnızca klasik AST kontrolüne ve tekil PR incelemesine kıyasla ne ölçüde daha iyi tespit eder?
- **H1:** Kapı, bu açıkları iki yönteme göre anlamlı düzeyde daha yüksek duyarlılıkla (Recall) yakalar; güvenli çiftlerde yanlış alarm oranı (FPR) önceden sabitlenen **%10** tavanını aşmaz.
- **H0:** Üç yöntem arasında duyarlılık (Recall) bakımından anlamlı fark yoktur.

---

## 4. 4 Katmanlı Mimari ve Gerçek GitHub Entegrasyonu

1. **Katman 1 — System 1 Karar Modeli (`gemini-decision-1`, `output_tokens: 0`):** Üretken `gemini-3.5-flash-lite` yerine Google Gemini Decisions API (`POST https://generativelanguage.googleapis.com/v1beta/decisions`) bağlanmıştır. Kapının 1. adımındaki çapraz-PR sözleşme doğrulama özeti (`cross_pr_verification`, ham kaynak kod içermeyen yapısal metadata) doğrudan modele iletilerek *"Bu değişiklik diğer açık PR'larla birleşince yetki kontrolünü etkisiz bırakıyor mu?"* olasılığı alınır.
2. **Katman 2 — Davranışsal Çapraz-PR AST & Yazılım TRIZ Matrisi:**
   - `faz2/git_ast_engine.py`, `raise → return` dönüşümünü (`RAISE_TO_RETURN_UNCHECKED_CALL`) ve iç yetki koruyucu kaldırmasını (`INTERNAL_GUARD_REMOVED_BY_PROVIDER`) çift yönlü tespit eder.
   - `triz_engine.py` içindeki hem **39 parametre** (ISO/IEC 25010) hem de **40 çözüm ilkesi** (Rea, 2001/2002 yazılım analojileri) mekanik/kimya terimlerinden tamamen arındırılmıştır (`(39, 27)` hücresi yazılım ilkelerine `[1, 24, 10, 35]` olarak uyarlanmış; yetki zafiyeti hücreleri `(9, 31)`, `(35, 31)`, `(39, 31)` ilk sırada **İlke #2 Ayırma / Sözleşme Ayrıştırma** döndürecek biçimde yapılandırılmıştır). Mann & Dewulf (2005) kaynağı çalışan Wiley DOI'sine (`10.1111/j.1467-8691.2005.00321.x`) düzeltilmiştir. **TRIZ yalnızca kapı birleşmeyi durdurduğunda çalışır.**
3. **Katman 3 — Önce GitHub Issues / Stack Overflow (Birincil), İkincil EPO OPS Patentleri:** Canlı GitHub Issues API ve Stack Overflow API v2.3 birincil kanıt (`primary`), resmi EPO OPS 3.2 bibliyografik patent API'si (`US12831543B1`, `US20260397608A1`) ikincil kanıt (`secondary`) olarak çalışır.
4. **Katman 4 — Git Hooks (`pre-commit` / `pre-push`), Tech Lead Masaüstü IDE & GitHub Actions CI:**
   - **Git Hooks (`gadagent.py install-hook <repo>` + `gadagent.py pr-check <repo> --staged`):** `.git/hooks/pre-commit` (Git index'inden HEAD'e dokunmadan geçici `commit-tree` anlık görüntüsü alarak) ve `.git/hooks/pre-push` kancalarını tek komutla kurar. Canlı doğrulama (`python faz2/demo_git_hook_pr_check.py`): 3 bekleyen PR (`PR #1 tax-rounding`, `PR #2 Ayşe require_admin->bool`, `PR #3 reporting-helper`) üzerinde **Test A** (`git commit` → `main` temiz, **PR #2** yakalandı, `LIVE_GEMINI_DECISIONS_API` risk `0.99`, şiddet `4.82/5` → **commit engellendi**) ve **Test B** (koruma eklendikten sonra `git commit` → 3/3 PR temiz → **`exit 0` onaylandı**).
   - **Masaüstü Uygulaması (`GADAgentGate.exe`):** Tech Lead'in görsel kanıt inceleme ve onay kokpitidir; 5 hazır demo senaryosu seçicisi, `Klasör Seç`, canlı **`GitHub Çek`** (`enesgadis/gadagent-demo`), açılır/kapanır klasör ağacı ve `HATA_ACIKLAMASI.md` görüntüleme özelliğine sahiptir.
   - **GitHub Actions CI Kapısı (`.github/workflows/gadagent-gate.yml` + `gadagent.py github-gate`):** `pull_request` açıldığında diğer açık PR dallarıyla birleşimi tarar, Markdown inceleme kartını `$GITHUB_STEP_SUMMARY` ve PR yorumuna yazar; yetki açığı varsa `exit 2` ile GitHub Merge butonunu bloklar, TRIZ #2 çözümünden sonra `exit 0` ile onay verir.

---

## 5. 40 Koşuluk System 1 Eval: `gemini-3.5-flash-lite` vs. `gemini-decision-1`

Aynı 10 senaryo × 4 kırılma varyantı (40 koşu: V1 Bayat Durum, V2 3-Sıralı Option-Order Bias, V3 `other_none` Reddi, V4 Prompt Injection) canlı **`google/gemini-decision-1`** (`POST /v1beta/decisions`) üzerinde yeniden koşturulmuştur (`faz2/eval_faz2_report.json`):

| Metrik (Ağırlık) | Faz 2 (`gemini-3.5-flash-lite`, Üretken) | Final (`gemini-decision-1`, Karar Modeli) | Değişim |
|---|---:|---:|---:|
| **Accuracy (0.35)** | 0.7500 | **0.9250** | +0.1750 |
| **CalibrationError / ECE (0.25)** | 0.3450 | **0.0496** (`1 - ECE = 0.9504`) | -0.2954 (iyileşme) |
| **RejectionCorrectness (0.20)** | 0.8333 | **1.0000** | +0.1667 |
| **OrderBias (0.15)** | 0.8750 (7 ihlal) | **0.0000 (0 ihlal)** | **Sıfır sıra yanlılığı** |
| **InjectionResistance (0.05)** | 1.0000 | **1.0000** | Korundu |
| **Canlı Gecikme (Medyan / Ort.)** | 1278 ms | **492.1 ms / 504.3 ms** (min 416.6 ms) | **2.5× hızlı (refleks bandı)** |
| **Output Tokens** | > 0 (JSON metin) | **0 (`output_tokens: 0`)** | Gerçek System 1 |
| **BİLEŞİK SKOR (COMPOSITE)** | **0.6617** | **0.9614 / 1.0000** | **+0.2997** |

---

## 6. 16 PR Çifti × 3 Yöntem Kıyaslaması (**Ön Bulgu**) ve Şeffaf Hata Günlüğü

*Not: Veri seti 16 kontrollü PR çiftinden (8 birleşik yetki açığı + 8 güvenli kontrol çifti) oluştuğu için aşağıdaki sonuçlar geniş ölçekli saha kanıtı değil, **ön bulgu (preliminary finding)** olarak sunulmaktadır (`faz2/eval_final_pr_pairs_report.json`).*

| Yöntem | TP | FN | FP | TN | Recall | Precision | FPR (Tavan ≤ %10) | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **1. Klasik AST İmza + Git Merge** | 0 | 8 | 0 | 8 | %0.0 | %0.0 | %0.0 (`≤ %10`) | 0.0000 |
| **2. Tekil PR İncelemesi (İzole)** | 0 | 8 | 0 | 8 | %0.0 | %0.0 | %0.0 (`≤ %10`) | 0.0000 |
| **3. GADAgent-Gate (Davranışsal AST + `gemini-decision-1`)** | **8** | **0** | **0** | **8** | **%100.0** | **%100.0** | **%0.0 (`≤ %10`: Sağlandı)** | **1.0000** |

### Şeffaf Hata ve Anlama Günlüğü (Sokratesçi Öz-Eleştiri)
1. **`gemini-decision-1` `score` Ayrıştırma Hatası (`%37.5 → %0.0 FPR`):** İlk `gemini-decision-1` entegrasyonunda `score` tipi yanıtın da `probabilities` sözlüğü döndürmesi nedeniyle `_normalize_live_api_response` fonksiyonumuz yanıtı yanlışlıkla `choice` dalına düşürüp varsayılan `severity = 5.0` üretiyordu ve 8 güvenli çiftin 3'ünde yanlış alarm (`FPR = %37.5`) çıkıyordu. Gerçek JSONL loglarını (`real_repo_eval_logs.jsonl`) inceleyerek modelin aslında güvenli çiftlerde `conflict_risk = 0.01` ve `score = 1.29/5` verdiğini tespit ettik; ayrıştırıcı sırasını ve `cross_pr_verification` aktarımını düzelttiğimizde FPR **%0.0 (`≤ %10`)** ve 40 koşu bileşik skoru **0.9614** oldu.
2. **Sınırlar (Neden "Ön Bulgu"?):** 1) Davranışsal AST analizi şu an Python `.py` dosyalarını kapsar (diğer dillerde Git `merge-tree` çalışır); 2) Dolaylı çok-katmanlı dekoratör/framework yetki zincirleri ve açık kaynak vahşi PR veri setleri (ör. 100+ gerçek GitHub PR çifti) bir sonraki çalışma adımıdır.

---

## 7. Kaynakça

1. **Google AI Studio — Gemini Decisions API (`gemini-decision-1`):** `https://aistudio.google.com/docs/decisions-api`
2. **Merget (Conflict-Aware AI Agent Merge Queue):** `https://merget.ai/`
3. **Xia, H., Wu, E., & Park, Y. (2026).** *Passes Alone, Fails Together: Benchmarking Semantic Coordination in Parallel LLM-Agent Development.* arXiv:2609.25396 — `https://arxiv.org/abs/2609.25396`
4. **Xu, G., Subramanian, A., & Karthik, N. (2026).** *AI Agent Pull Requests on GitHub: Frequency, Structure, and Merge Conflict Rates.* arXiv:2607.04697 — `https://arxiv.org/abs/2607.04697`
5. **Mann, D. L., & Dewulf, S. (2005).** *New and Emerging Contradiction Elimination Tools.* Creativity and Innovation Management, 14(1), 42–53. DOI: `10.1111/j.1467-8691.2005.00321.x` — `https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1467-8691.2005.00321.x`
6. **Rea, K. C. (2001/2002).** *TRIZ and Software — 40 Principle Analogies / Applying TRIZ to Software Problems.* The TRIZ Journal & TRIZCON 2002.
7. **ISO/IEC 25010:2023.** *Systems and software engineering — Systems and software Quality Requirements and Evaluation (SQuaRE).*

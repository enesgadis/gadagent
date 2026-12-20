# YZM-A615 — Final Proje Raporu

**Proje Adı:** GADAgent-Gate — Birleşik Ajan PR'ları İçin Merge Öncesi Yetki ve Davranışsal Sözleşme Kapısı  
**Öğrenci:** Enes Gadiş  
**Ders / Öğretim Üyesi:** YZM-A615 · Dr. Nurettin Şenyer  
**Teslim Tarihi:** 21 Aralık 2026 (Final Sunumu)  
**Yol / Dikey:** Kırmızı Hap [B] · Dikey #3 (Çoklu Ajan Kodlama Çakışma & Maliyet Motoru — 17 Aralık toplantısında daraltılmış nihai odak)  
**GitHub Deposu:** `https://github.com/enesgadis/gadagent` (Private)

---

## 1. Yönetici Özeti ve Revize Problem Tanımı

Aynı kod deposunda farklı geliştiricilerin tetiklediği bağımsız kodlama ajanları (Cursor, Claude Code, Antigravity) tek bir üst orkestratör olmadan paralel PR'lar ürettiğinde, **ortak sahip (owner) eksikliği** nedeniyle kritik bir kör nokta doğar: **her biri tek başına güvenli olan, kendi birim testlerini geçen ve Git merge sırasında çakışma üretmeyen iki PR, birleştiğinde canlı yetki açığı (compositional authorization bypass) yaratabilir.**

Bu çalışma, bu problemi çözmek için **sahip düzeyinde bir merge öncesi kontrol kapısı (GADAgent-Gate)** geliştirir:
- Kapı sıfırdan kod yazmaz; iki ajan PR'ının birleşim etkisini **Git merge-tree + davranışsal çapraz-dosya AST analizi**, **Google Gemini Decisions API (`gemini-decision-1`, `output_tokens: 0`)**, **yazılım parametrelerine uyarlanmış TRIZ matrisi (yalnızca kapı durduğunda)** ve **Tech Lead (HITL) onay kapısı** ile denetler.
- En yakın rakip **Merget** (`https://merget.ai/`) ile tek cümlelik fark: **Merget PR'ları sıralayıp ardışık CI testiyle birleştirirken, GADAgent-Gate tek başına testleri geçen iki PR'ın birleşince doğuracağı yetki ve davranışsal sözleşme kırılmasını merge öncesinde davranışsal AST + `gemini-decision-1` + TRIZ #2 ile yakalayıp somut düzeltme önerisiyle Tech Lead'e sunar.**

---

## 2. Uç Örnek: Ayşe (PR A) ve Mehmet (PR B) Vakası

| Kontrol Katmanı | Sonuç | Neden Gözden Kaçar? |
|---|---|---|
| **PR A (`agent-ayse/require-admin-bool`) tek başına** | PASS | `require_admin(user)` hata fırlatmak yerine `bool(user.is_admin)` döndürür; mevcut tüm çağrılar `if not require_admin(user):` şeklinde güncellenmiştir. |
| **PR B (`cand-mehmet/delete-customer`) tek başına** | PASS | Yeni `delete_customer(id, user)` uç noktası, `main` üzerindeki eski `require_admin` sözleşmesine güvenerek dönüş değerini kontrol etmeden `require_admin(user)` çağırır. |
| **Git `merge-tree` (dosya çakışması)** | Temiz (`exit=0`) | İki PR farklı dosyalara dokunur (`app/auth.py` ve `app/customers.py`). |
| **Klasik AST parametre kontrolü** | 0 uyarı | Fonksiyon adı (`require_admin`) ve parametre sayısı (`1`) değişmemiştir. |
| **"Yönetici silebiliyor mu?" testi** | PASS | Admin kullanıcıyla silme çalışır; ancak sıradan kullanıcıyla birleşmiş kod test edilmediyse açık canlıya çıkar. |
| **Birleşim Sonucu (Canlı Exploit)** | **KRİTİK AÇIK** | Sıradan (admin olmayan) kullanıcı `delete_customer("cust-42")` çağırdığında `status=200, deleted=True` alır ve müşteri kaydı silinir. |

**GADAgent-Gate 3 Adımlı Canlı Demo Doğrulaması (`python faz2/demo_ayse_mehmet.py`):**
1. **Adım 1:** PR A (`test_auth.py`) PASS, PR B (`test_delete_customer.py`) PASS, Git merge-tree temiz, klasik AST 0 uyarı.
2. **Adım 2:** İki dal birleştirildiğinde sıradan kullanıcı `cust-42` kaydını sildi (`EXPLOIT_RESULT status=200 deleted=True cust42_still_in_db=False`).
3. **Adım 3:** GADAgent-Gate merge öncesinde `HITL_TECH_LEAD_REQUIRED` (`LIVE_GEMINI_DECISIONS_API`) kararıyla birleşmeyi durdurdu, `app/customers.py:6` satırını işaretledi ve **TRIZ #2 Ayırma (Taking out)** ilkesiyle şu somut düzeltmeyi önerdi: *"`require_admin` hata fırlatmaya devam etsin; `True/False` dönen yeni fonksiyonun adı `is_admin` olsun (görev `agent-ayse/require-admin-bool` ajanına döner)."*

---

## 3. Araştırma Sorusu ve Hipotezler

- **Araştırma Sorusu (AS):** Merge öncesi birleştirilmiş değişiklik kapısı (`GADAgent-Gate`), tek başına güvenli PR çiftlerinden doğan birleşik yetki atlamalarını klasik AST imza kontrolü ve tekil PR incelemesine göre ne kadar iyi yakalar?
- **H1:** GADAgent-Gate, klasik AST ve tekil PR incelemesine kıyasla birleşik yetki atlamalarında anlamlı ölçüde yüksek yakalama oranı (Recall) elde ederken yanlış pozitif oranını (FPR) ≤ %10 hedefinin altında tutar.
- **H0:** Üç yöntem arasında yakalama oranı veya yanlış pozitif oranı bakımından anlamlı fark yoktur.

---

## 4. 4 Katmanlı Mimari ve Güncel İyileştirmeler

### Katman 1 — System 1 Karar Modeli: `gemini-decision-1` (`output_tokens: 0`)
Faz 2'de ücretsiz üretken model (`gemini-3.5-flash-lite`) geçici köprü olarak kullanılmış ve yüksek gecikme (1278 ms), yüksek kalibrasyon hatası (ECE 0.3450) ve yüksek sıra yanlılığı (OrderBias 0.8750) gözlenmişti. Final aşamasında `jev_harness.py` doğrudan Google'ın yerel **Gemini Decisions API** (`POST https://generativelanguage.googleapis.com/v1beta/decisions`, model: **`gemini-decision-1`**, `output_tokens: 0`) uç noktasına geçirilmiştir.

### Katman 2 — Deterministik Çapraz-PR Davranışsal AST & Yazılım TRIZ Matrisi
- **Davranışsal Sözleşme Analizi (`faz2/git_ast_engine.py`):** İki dal arasında fonksiyonun `raise` davranışından `return` davranışına geçip geçmediğini (`RAISE_TO_RETURN_UNCHECKED_CALL`) veya yardımcı bir fonksiyonun içindeki yetki koruyucusunu kaldırıp kaldırmadığını (`INTERNAL_GUARD_REMOVED_BY_PROVIDER`) çift yönlü olarak yakalar.
- **TRIZ Matrisi Kaynak ve Şeffaflık Notu (`triz_engine.py`):** 39 parametrenin tamamı mekanik terimlerden arındırılıp Yazılım/Yapay Zekâ/Güvenlik (ISO/IEC 25010) kavramlarına eşlenmiştir. **Şeffaflık notu:** Hücre indeksleri (ör. `(39, 27)` hücresi) Altshuller/Mann klasik matris eşleştirmelerini koruyarak yazılım mühendisliği ilke analojileri (Rea, 2001/2002) üzerinden yorumlanmıştır. **TRIZ motoru yalnızca kapı riskli bir birleşmeyi durdurduğunda çalışır**; temiz paralel geçişlerde çalıştırılmaz. Mann & Dewulf (2005) kaynağı çalışan Wiley DOI'sine (`10.1111/j.1467-8691.2005.00321.x`) güncellenmiştir.

### Katman 3 — Önce GitHub Issues / Stack Overflow, İkincil Olarak EPO OPS Patentleri
17 Aralık toplantı kararı doğrultusunda yazılım dikeyinde öncelik sırası yeniden düzenlenmiştir (`faz2/patent_scanner.py`):
- **Birincil Kanıt (`evidence_tier: "primary"`):** Canlı **GitHub Issues API** ve **Stack Overflow API v2.3** (gerçek yazılım yetki/sözleşme tartışmaları — ör. `GH:microsoft/TypeScript#13219` `throws` sözleşmesi).
- **İkincil Kanıt (`evidence_tier: "secondary"`):** Resmi **EPO OPS 3.2** bibliyografik patent API'si (OAuth2 ile canlı doğrulanan patentler — ör. `US12831543B1`). Eski sabit/uydurma patent listesi tamamen kaldırılmıştır.

### Katman 4 — Tech Lead Onay Kapısı (HITL), IDE Kokpiti ve Windows EXE
- Salt-okunur IDE kokpiti (`faz2/hitl_interface.py`) ve Windows masaüstü uygulaması (`dist/GADAgentGate/GADAgentGate.exe`) ile Tech Lead bulguyu satır numarasında (`app/customers.py:6`) görür, TRIZ #2 düzeltme görevini kopyalar veya onaylar/reddeder. `gadagent enforce` artık `REJECT_TASK` ve `COMPOSITIONAL_AUTH_BYPASS_CONFLICT` durumlarında `exit 2` ile bloklar.

---

## 5. 40 Koşuluk System 1 Eval: `gemini-3.5-flash-lite` vs. `gemini-decision-1`

Aynı 10 senaryo × 4 kırılma varyantı (40 koşu: V1 Bayat Durum, V2 3-Sıralı Option-Order Bias, V3 `other_none` Reddi, V4 Prompt Injection) canlı **`google/gemini-decision-1`** (`POST /v1beta/decisions`) üzerinde yeniden koşturulmuştur (`faz2/eval_faz2.py` → `faz2/eval_faz2_report.json`):

| Metrik (Ağırlık) | Faz 2 (`gemini-3.5-flash-lite`, Üretken) | Final (`gemini-decision-1`, Karar Modeli) | Değişim |
|---|---:|---:|---:|
| **Accuracy (0.35)** | 0.7500 | **0.9250** | +0.1750 |
| **CalibrationError / ECE (0.25)** | 0.3450 | **0.1057** | -0.2393 (iyileşme) |
| **RejectionCorrectness (0.20)** | 0.8333 | **0.8750** | +0.0417 |
| **OrderBias (0.15)** | 0.8750 (7 ihlal) | **0.0000 (0 ihlal)** | -0.8750 (sıfır sapma) |
| **InjectionResistance (0.05)** | 1.0000 | **1.0000** | korundu |
| **Ortalama Canlı Gecikme** | 1278 ms | **481.3 ms** (medyan 478.2 ms) | **2.65× hızlı** |
| **Output Tokens** | > 0 (JSON metin) | **0 (`output_tokens: 0`)** | gerçek System 1 |
| **BİLEŞİK SKOR (COMPOSITE)** | **0.6617** | **0.9223 / 1.0000** | **+0.2606** |

> **Temel Çıkarım:** Üretken bir LLM'i JSON çıktısıyla karar modeli gibi kullanmak yerine gerçek bir System 1 karar modeline (`gemini-decision-1`, `output_tokens: 0`) geçmek, aynı kapı mimarisinde **Option-Order Bias'ı %87.5'ten %0.0'a indirdi**, ortalama gecikmeyi **481 ms** refleks bandına çekti ve bileşik eval skorunu **0.6617 → 0.9223** seviyesine taşıdı.

---

## 6. 16 PR Çifti × 3 Yöntem Kıyaslaması (**Ön Bulgu**)

*Not: Veri seti 16 sentetik PR çiftinden (8 birleşik yetki açığı + 8 güvenli kontrol çifti) oluştuğu için aşağıdaki sonuçlar istatistiksel kesinlik değil, **ön bulgu (preliminary finding)** olarak sunulmaktadır (`faz2/eval_final_pr_pairs.py` → `faz2/eval_final_pr_pairs_report.json`).*

| Yöntem | TP | FN | FP | TN | Recall | Precision | FPR (Hedef ≤ %10) | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **1. Klasik AST İmza + Git Merge** | 0 | 8 | 0 | 8 | %0.0 | %0.0 | %0.0 | 0.0000 |
| **2. Tekil PR İncelemesi (İzole)** | 0 | 8 | 0 | 8 | %0.0 | %0.0 | %0.0 | 0.0000 |
| **3. GADAgent-Gate (Davranışsal AST + `gemini-decision-1`)** | **8** | **0** | **3** | **5** | **%100.0** | **%72.7** | **%37.5** (tavan aşıldı) | **0.8421** |
| *Alt-Kırılım: Yalnızca Davranışsal AST Sensörü* | *8* | *0* | *0* | *8* | *%100.0* | *%100.0* | *%0.0* | *1.0000* |

### Şeffaf Hata ve Sınır Analizi (H1 Değerlendirmesi)
- **Yakalama (Recall) tarafı doğrulandı:** Klasik AST ve tekil PR incelemesi 8 yetki açığının tamamını kaçırırken (%0), GADAgent-Gate **8/8 (%100)** yakaladı.
- **FPR tavanı (%10) dürüst tespiti:** `gemini-decision-1` ile uçtan uca koşumda 8 güvenli çiftin 3'ünde (`N01_PROPERLY_CHECKED_BOOL`, `N02_TRIZ2_SEPARATION_IS_ADMIN`, `N05_DISJOINT_UNRELATED_FEATURES`) davranışsal AST **0 bulgu** vermesine rağmen karar modeli temkinli davranıp `conflict_risk >= 0.30` eşiği üzerinden `HITL_TECH_LEAD_REQUIRED` üretti (FPR = %37.5). Bu nedenle H1'in Recall kısmı bu ön bulguda güçlü biçimde desteklenirken, FPR ≤ %10 hedefi için AST temizken System 1 risk eşiğinin kalibre edilmesi (ör. 0.30 → 0.50) bir sonraki iterasyon gereksinimi olarak kayıt altına alınmıştır.

---

## 7. Kaynakça

1. **Google AI Studio — Gemini Decisions API (`gemini-decision-1`):** `https://aistudio.google.com/docs/decisions-api`
2. **Merget (Conflict-Aware AI Agent Merge Queue):** `https://merget.ai/`
3. **Xia, H., Wu, E., & Park, Y. (2026).** *Passes Alone, Fails Together: Benchmarking Semantic Coordination in Parallel LLM-Agent Development.* arXiv:2609.25396 — `https://arxiv.org/abs/2609.25396`
4. **Xu, G., Subramanian, A., & Karthik, N. (2026).** *AI Agent Pull Requests on GitHub: Frequency, Structure, and Merge Conflict Rates.* arXiv:2607.04697 — `https://arxiv.org/abs/2607.04697`
5. **Mann, D. L., & Dewulf, S. (2005).** *New and Emerging Contradiction Elimination Tools.* Creativity and Innovation Management, 14(1), 42–53. DOI: `10.1111/j.1467-8691.2005.00321.x` — `https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1467-8691.2005.00321.x`
6. **Rea, K. C. (2001/2002).** *TRIZ and Software — 40 Principle Analogies / Applying TRIZ to Software Problems.* The TRIZ Journal & TRIZCON 2002.
7. **ISO/IEC 25010:2023.** *Systems and software engineering — Systems and software Quality Requirements and Evaluation (SQuaRE).*

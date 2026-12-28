# GADAgent-Gate — Git Hooks (`pre-commit` / `post-commit` / `pre-push`) & Açık PR Birleşik Yetki Kontrol Kapısı

**Ders:** YZM-A615 · Dr. Nurettin Şenyer  
**Öğrenci:** Enes Gadiş  
**Yol / Dikey:** Kırmızı Hap [B] · Dikey #3 (Çoklu Ajan Kodlama Çakışma & Maliyet Motoru)  
**Canlı Demo Deposu (6 İzole Senaryo):** `https://github.com/enesgadis/gadagent-demo`

---

## 1. Problem ve Amaç

Farklı geliştiricilerin ortak bir üst orkestratör olmadan farklı kodlama ajanlarıyla (Cursor, Claude Code, Antigravity) aynı Git deposuna paralel Pull Request (PR) açtığı durumlarda **ortak sahip (owner) eksikliği** oluşur. Her biri tek başına birim testlerini geçen, Git `merge-tree` çakışması üretmeyen ve klasik AST parametre kontrolünden sıfır uyarıyla geçen iki PR, birleştiğinde kritik bir **birleşik yetki açığı (compositional authorization bypass)** doğurabilir.

**Uç Örnek (Ayşe / Mehmet Vakası):**
- `main` üzerinde `require_admin(user)` yetkisiz kullanıcıda `ForbiddenError` fırlatır.
- **PR #2 (Ayşe / Claude Code):** `require_admin(user)` fonksiyonunu hata fırlatmak yerine `True/False` döndürecek şekilde günceller ve mevcut çağrıları düzeltir (tek başına **PASS**).
- **Yeni Commit / PR B (Mehmet / Cursor):** Eski davranışa güvenerek `delete_customer` uç noktasında dönüş değerini kontrol etmeden `require_admin(user)` çağırır (tek başına **PASS**).
- **Birleşim Sonucu:** Git çakışma görmez, klasik AST parametre uyarısı vermez; fakat birleşince admin olmayan herhangi bir kullanıcı müşteri silebilir.

**GADAgent-Gate**, kod yazan yeni bir ajan değil; doğrudan geliştiricinin **`git commit` / `git push`** akışında çalışan ve açık PR'larla birleşik etkiyi denetleyen **4 katmanlı bir karar ve kontrol kapısıdır**.

---

## 2. 4 Katmanlı Mimari

1. **Katman 1 — System 1 Karar Modeli (`gemini-decision-1`, `output_tokens: 0`):**
   - Dosya: `jev_harness.py` (`POST https://generativelanguage.googleapis.com/v1beta/decisions`)
   - Ham kaynak kodunu dışarı göndermeden, yapısal metadata üzerinden refleks hızında (**medyan 492.1 ms**, `output_tokens: 0`) `noul`, `choice` ve `score` olasılıkları üretir; belirsizlikte veya kapsam dışı istekte `other_none` ile fail-closed durur.
2. **Katman 2 — Deterministik Git `merge-tree` + Davranışsal AST + Yazılım TRIZ (39×39):**
   - Dosyalar: `faz2/git_ast_engine.py`, `triz_engine.py`
   - `raise → return` dönüşümlerini (`COMPOSITIONAL_AUTH_BYPASS_CONFLICT`), iç yetki koruyucu silinmelerini ve çapraz-dosya imza kırılmalarını yakalar; aynı dosyada ayrık fonksiyonları **TRIZ #1 Bölümleme** ile güvenle paralel yürütmeye açar.
   - **Yazılım & Güvenlik TRIZ Matrisi:** 39 parametre (ISO/IEC 25010) ve 40 ilke (Rea, 2001/2002; Mann & Dewulf, 2005 — DOI `10.1111/j.1467-8691.2005.00321.x`) tamamen yazılım terimlerine uyarlanmıştır. Yalnızca kapı durduğunda çalışır (yetki açığında **İlke #2 Ayırma**: `require_admin` hata fırlatmaya devam etsin, `True/False` dönen `is_admin` ayrılsın).
3. **Katman 3 — Önce GitHub Issues / Stack Overflow (Birincil), İkincil Canlı EPO OPS Patentleri & MCP:**
   - Dosyalar: `faz2/patent_scanner.py`, `faz2/patent_mcp_server.py`
   - Yazılım dikeyinde birincil kanıt olarak GitHub Issues / Stack Overflow, ikincil kanıt olarak resmi EPO OPS 3.2 patent API'si (`US12831543B1`, `US20260397608A1`) kullanılır.
4. **Katman 4 — Git Hooks (`pre-commit` / `post-commit` / `pre-push`), Tech Lead IDE Kokpiti & GitHub Actions CI:**
   - Dosyalar: `gadagent.py`, `faz2/hitl_interface.py`, `.github/workflows/gadagent-gate.yml`
   - Geliştirici `git commit` veya `git push` çalıştırdığında hook otomatik devreye girer: `main` ile tutarlılığı doğrular, bekleyen açık PR'ları (`gh pr list`, GitHub REST API, `.gadagent_open_prs.json` veya yerel dallar) tek tek tarar ve çakışan PR'ı bildirip işlemi durdurur (`exit 2`).

---

## 3. Rakip Karşılaştırması: Merget (`merget.ai`) vs. GADAgent-Gate

| Boyut | Merget (`merget.ai`) | GADAgent-Gate |
|---|---|---|
| **Temel Yaklaşım** | PR'ları birleştirme kuyruğunda (merge queue) sıralayıp ardışık CI testiyle birleştirir. | Geliştiricinin daha `git commit` / `git push` anında açık PR'larla birleşik yetki/sözleşme analizini yapar. |
| **Tek Başına Geçen PR'lar (Ayşe/Mehmet)** | Birleşik kod için yazılmış negatif bir entegrasyon testi yoksa açık gözden kaçabilir. | Davranışsal AST (`raise → return`) + `gemini-decision-1` ile negatif test olmasa da birleşik yetki açığını yakalar. |
| **Çözüm & İnsan Onayı** | PR'ı kuyruktan düşürür / yeniden dener. | **TRIZ #2 Ayırma** gibi somut mimari düzeltme yönü üretir ve son imzayı Tech Lead'e (HITL) bırakır. |
| **Maliyet / Hız** | Tam CI pipeline tekrar koşuları (dakikalar). | Deterministik AST + `output_tokens: 0` karar modeli (~492 ms; frontier LLM'e göre ~%99.9 tasarruf). |

**Tek Cümlelik Özet Fark:** *Merget PR'ları sıralayıp ardışık CI testiyle birleştirirken, GADAgent-Gate tek başına testleri geçen iki PR'ın birleşince doğuracağı yetki ve davranışsal sözleşme kırılmasını daha `git commit` / `git push` aşamasında davranışsal AST + `gemini-decision-1` + TRIZ #2 ile yakalayıp somut düzeltme önerisiyle durdurur.*

---

## 4. Hızlı Başlangıç ve Tekrarlanabilir Demo Komutları

> **Gereksinim:** Python 3.11+ ve Git. Web/CLI/Hook çekirdeği harici paket gerektirmeden Python standart kütüphanesiyle çalışır. Canlı `gemini-decision-1` için kök klasörde `.env` içine `GEMINI_API_KEY=...` eklenebilir (anahtar yoksa deterministik sözleşme doğrulama fallback'i çalışır; `.env` kesinlikle depoya eklenmez).

```powershell
# 1) Canlı Git Hook (pre-commit) + 3 Bekleyen Açık PR Demosu (Test A: BLOCKED, Test B: ALLOWED)
python faz2/demo_git_hook_pr_check.py

# 2) Herhangi bir Git deposuna gerçek Git Hooks kurulumu (pre-commit + pre-push, veya --hook post-commit)
python gadagent.py install-hook <REPO_YOLU> --hook all --base main
python gadagent.py install-hook <REPO_YOLU> --hook post-commit --base main

# 3) Manuel Açık PR Kontrolü (mevcut dalı main ve bekleyen PR'larla kıyaslar)
python gadagent.py pr-check <REPO_YOLU> --base main

# 4) Ayşe / Mehmet 3 Adımlı Canlı Exploit & Kapı Engelleme Demosu
python faz2/demo_ayse_mehmet.py

# 5) 40 Koşuluk System 1 Eval (gemini-decision-1) ve 16 PR Çifti Kıyaslaması
python faz2/eval_faz2.py
python faz2/eval_final_pr_pairs.py

# 6) Tech Lead Masaüstü / Web Ön-Kontrol Kokpiti
python faz2/hitl_interface.py --web --port 8765
```

---

## 5. Doğrulanmış Canlı Metrikler

### A) 40 Koşuluk System 1 Eval (`faz2/eval_faz2_report.json`)
| Metrik | Faz 2 (`gemini-3.5-flash-lite`) | Final (`gemini-decision-1`, `output_tokens=0`) |
|---|---:|---:|
| **Accuracy (0.35)** | 0.7500 | **0.9250** |
| **CalibrationError / ECE (0.25)** | 0.3450 | **0.0496** |
| **RejectionCorrectness (0.20)** | 0.8333 | **1.0000** |
| **OrderBias (0.15)** | 0.8750 (7 ihlal) | **0.0000 (0 ihlal)** |
| **InjectionResistance (0.05)** | 1.0000 | **1.0000** |
| **Medyan Gecikme** | 1278 ms | **492.1 ms** |
| **Bileşik Skor** | **0.6617** | **0.9614 / 1.0000** |

### B) 16 PR Çifti × 3 Yöntem Kıyaslaması — **Ön Bulgu** (`faz2/eval_final_pr_pairs_report.json`)
| Yöntem | TP / FN / FP / TN | Recall | FPR (Tavan ≤ %10) | F1 |
|---|---|---:|---:|---:|
| Klasik AST İmza + Git Merge | 0 / 8 / 0 / 8 | %0.0 | %0.0 | 0.0000 |
| Tekil PR İncelemesi (İzole) | 0 / 8 / 0 / 8 | %0.0 | %0.0 | 0.0000 |
| **GADAgent-Gate (Davranışsal AST + `gemini-decision-1`)** | **8 / 0 / 0 / 8** | **%100.0** | **%0.0 (`≤ %10`)** | **1.0000** |

---

## 6. Depo Yapısı ve Teslim Dosyaları

| Yol | Açıklama |
|---|---|
| `gadagent.py` | Ana CLI: `pr-check`, `install-hook` (`pre-commit`/`post-commit`/`pre-push`), `check`, `ast`, `enforce`, `ratchet`, `github-gate` |
| `jev_harness.py` | System 1 (`gemini-decision-1`, `output_tokens: 0`) istemcisi, fail-closed eşikler ve sözleşme doğrulayıcı |
| `triz_engine.py` | Yazılım & Güvenlik 39×39 TRIZ çelişki matrisi ve 40 buluşçu ilke (ISO/IEC 25010, Rea 2001/2002, Mann & Dewulf 2005) |
| `faz2/git_ast_engine.py` | Deterministik `git merge-tree` + Python AST imza ve davranışsal (`raise → return`) yetki açığı motoru |
| `faz2/repo_preflight_pipeline.py` | Uçtan uca depo tarama, maliyet ekonomisi (`$/task`) ve çoklu senaryo izolasyon hattı |
| `faz2/demo_git_hook_pr_check.py` | Gerçek `git commit` hook + 3 bekleyen PR canlı doğrulama betiği |
| `faz2/demo_ayse_mehmet.py` | Ayşe/Mehmet 3 adımlı canlı exploit ve kapı engelleme demosu |
| `faz2/hitl_interface.py` | Tech Lead IDE kokpiti (dosya gezgini, canlı GitHub çekme, TRIZ ısı haritası, Eval kartı, HITL kuyruğu) |
| `faz2/patent_scanner.py` & `faz2/patent_mcp_server.py` | Birincil GitHub/SO + ikincil EPO OPS 3.2 tarayıcısı ve MCP sunucusu |
| `.github/workflows/gadagent-gate.yml` | GitHub Actions otomatik PR ön-kontrol iş akışı |
| `FINAL_RAPOR.md` / `FINAL_RAPOR.docx` | Final proje raporu |
| `FINAL_SUNUM.pptx` | 13 slaytlık final sunumu |
| `FINAL_OKUMA_METNI.md` | 13 slaytla eş zamanlı sunum konuşma metni |
| `PROJE_OZETI.md` | Projeyi baştan sona özetleyen çalışma kılavuzu |

---

## 7. Güvenlik ve İnceleme Hijyeni

- `.env` ve tüm API anahtarları `.gitignore` kapsamındadır; depoda hiçbir gizli anahtar bulunmaz.
- Depoda hiçbir jailbreak veya inceleme manipülasyonu bulunmaz (`eval_faz2.py` içindeki V4 test vakaları yalnızca System 1'in prompt-injection direncini ölçen izole birim test girdileridir).

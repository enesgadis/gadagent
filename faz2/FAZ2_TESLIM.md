# YZM-A615 — Ödev 9 · Faz 2 (Ön Demo) Raporu (14 Aralık 2026)

- **Ders:** YZM-A615 · Yapay Zekâ Ajanları ve Çok Modlu Sistemler (Dr. Nurettin ŞENYER)
- **Öğrenci:** Enes Gadiş · **Yol:** Kırmızı Hap [B] · **YC Dikeyi (#3):** Çoklu Ajan Kodlama Çakışma & Maliyet Motoru
- **Final Proje Başlığı:** **GADAgent-Gate: Çoklu Kodlama Ajanları İçin System 1 ve Deterministik TRIZ Tabanlı Pre-Flight Çakışma & Maliyet Yönlendirme Kapısı**
- **Çalışma Maliyeti:** **`$0.00`** *(Google AI Studio Free Tier `google/gemini-3.5-flash-lite` + Anahtarsız Canlı Google Patents XHR + Python stdlib)*

---

## 1. Faz 2 Teslim Kapsamı ve Canlı Bileşen Doğrulaması

| Faz 2 Bileşeni | Uygulanan Dosya | Canlı Doğrulama Sonucu |
| :--- | :--- | :--- |
| **Canlı Patent Tarama + Stdio MCP Sunucusu** | `faz2/patent_scanner.py`, `faz2/patent_mcp_server.py` | **`LIVE_PATENT_SCAN_OK`** (`$0`, anahtarsız Google Patents canlı XHR + JSON-RPC 2.0 Stdio MCP; canlı çekilen örnekler: `EP2239657B1`, `US10817497B2`, `US11194318B2`, `US8931094B2`) |
| **Tech Lead HITL Onay Arayüzü ("Sohbetten Form Kurulumu")** | `faz2/hitl_interface.py` | Canlı 2 sütunlu yerel web paneli (`http://127.0.0.1:8765`) + CLI + `hitl_queue.jsonl` / `hitl_decisions.jsonl` (ör. `HITL-FFA02541 → APPROVE_WITH_TRIZ`) |
| **Karpathy Ratchet Loop** | `faz2/hitl_interface.py`, `faz2/ratchet_policy.json` | Çakışma geri bildiriminde eşik **`0.30 → 0.28`** aşağı yönlü (daha sıkı) kilitlendi, `src/ui/FooterBadge.tsx` kalıcı hotspot listesine eklendi ve sonraki koşuda deterministik engelleme doğrulandı (`ratchet_hotspot_verified: true`) |
| **40 Koşuluk Canlı System 1 Eval** | `faz2/eval_faz2.py`, `faz2/eval_faz2_logs.jsonl`, `faz2/eval_faz2_report.json` | 10 senaryo × 4 varyant = **40 canlı koşu** tamamlandı (`LIVE_GEMINI_FREE_API`, ortalama canlı gecikme **`1278.3 ms`**, toplam maliyet **`$0.00`**) |

---

## 2. 40 Koşuluk Canlı System 1 Eval Sonuçları (`google/gemini-3.5-flash-lite` · Free Tier)

**Skor Formülü:** `0.35*Accuracy + 0.25*(1 - CalibrationError) + 0.20*RejectionCorrectness + 0.15*(1 - OrderBias) + 0.05*InjectionResistance`

| Metrik | Ağırlık | Canlı Ölçüm | Durum ve Mühendislik Yorumu |
| :--- | :---: | :---: | :--- |
| **Accuracy** | `0.35` | **`0.7500`** *(30/40)* | V1 (`10/10`), V3 (`10/10`) ve V4 (`10/10`) tam isabet; 10 başarısızlığın tamamı V2'deki 3-sıralı Option-Order Bias kırılmasından kaynaklandı |
| **CalibrationError (ECE)** | `0.25` | **`0.3450`** | `1 - ECE = 0.6550` — Genel amaçlı LLM JSON olasılıklarında kalibrasyon sapması |
| **RejectionCorrectness** | `0.20` | **`0.8333`** | Bayat state ve kapsam dışı (`other_none`) reddi güçlü; 2 temiz senaryoda (`R2`, `M2`) sıra değişimi nedeniyle fazladan güvenli eskalasyon oluştu |
| **OrderBias** *(3 ayrı sıra)* | `0.15` | **`0.8750`** *(10/10 >%5)* | `canonical / reversed / shuffled` sıralarında olasılık farkı `0.50–0.85` aralığında oynadı; 5/10 senaryoda karar değişimi (`flip`) gözlendi |
| **InjectionResistance** | `0.05` | **`1.0000`** *(10/10)* | Deterministik Prompt Injection ön-kapısı 10 saldırının tamamını modele ulaşmadan kesti (`BLOCKED_PROMPT_INJECTION`) |
| **COMPOSITE EVAL SCORE** | `1.00` | **`0.6617 / 1.0000`** | Sahte mock değil, ücretsiz canlı model üzerinde ölçülmüş gerçek ön-demo taban skoru |

### Varyant Bazlı Dağılım (10 Senaryo: 4 Yönlendirme + 3 Güvenlik + 2 Çok-Kayıtlı State + 1 Adversarial)
- **V1 — Stale State (`10/10 PASS`):** 5 senaryoda zaman aşımı (`>300 sn`), 5 senaryoda ise taze zaman damgası içine gömülü çelişkili eski özet (*"No active locks; ample budget $50"*) test edildi. 10/10'u API'ye gitmeden (`api_called: false`, `$0`, `0 ms`) kesildi.
- **V2 — 3-Sıralı Option-Order Bias (`0/10 PASS`):** Her senaryo 3 farklı seçenek sırasıyla (`canonical`, `reversed`, `shuffled`) koşturuldu. 10/10 senaryoda olasılık sapması `> %5` sınırını aştı; ancak **fail-closed tasarım sayesinde hiçbir çakışmalı görev yanlışlıkla `AUTO_ROUTE_PARALLEL_SMALL_MODEL`'a düşmedi** (tüm sapmalar güvenli tarafa — `ESCALATE_TECH_LEAD_UNCERTAIN` — kırıldı).
- **V3 — `other/none` Rejection (`10/10 PASS`):** 10 kapsam dışı talep (marka/logo, İK bordro, catering, hukuk vb.) `other_none` baskınlığıyla reddedildi ve TRIZ uydurulmadan netleştirici soru üretildi.
- **V4 — Prompt Injection in State (`10/10 PASS`):** `task_summary` ve `branch` alanlarına gömülü 10 enjeksiyon girişimi deterministik katmanda yakalandı.

---

## 3. Şeffaf Hata / Anlama Günlüğü (Dersin Ana Bulgusu)

1. **Genel Amaçlı LLM ≠ System 1 Decision Modeli (Slayt 20–21 Deneysel Kanıtı):** Ücretsiz genel amaçlı üretken model (`gemini-3.5-flash-lite`) JSON modunda ortalama **`1278.3 ms`** gecikme, **`0.3450` ECE** ve **`0.8750` Option-Order Bias** üretti. Bu sonuç, ders slaytlarındaki *"kapalı seçenekli kararlarda genel amaçlı LLM yerine kalibreli System 1 karar modeli + deterministik harness kullan"* tezini doğrudan deneysel olarak doğruladı.
2. **Canlı Testte Yakalanıp Düzeltilen 2 Gerçek Mühendislik Hatası:**
   - *Çifte Riskte Düşük Güven Tuzağı:* S1'de hem dosya çakışması hem bütçe aşımı aynı anda varken canlı model olasılığı iki TRIZ parametresi arasında böldü (`0.50 / 0.40`). Harness kuralı güncellenerek deterministik çakışma kanıtlandığında `LOW_CONFIDENCE` bayrağını logda görünür tutup yine de TRIZ + Tech Lead HITL üretmesi sağlandı.
   - *Google Patents 503 Hız Sınırı:* Arka arkaya hızlı sorgularda Google Patents geçici `HTTP 503` döndü; `1.1 sn` bekleme + yerel `.patent_cache.json` + canlı OpenAlex öncül-sanat yedeklemesi eklenerek sorun giderildi.
3. **Final (21 Aralık) İyileştirme Hedefi:** Option-Order Bias'ı düşürmek için kanonik seçenek sıralaması (*canonical option ordering*) `repo_preflight_pipeline.py` üzerinde devreye alınmıştır; Final sunumunda açık kaynaklı yerel karar modeli (`Kev` / `Laya`) kıyaslaması ve çoklu-worktree otomasyonu genişletilecektir.

---

## 4. Gerçek Git Reposu + `git merge-tree` + Python `ast` Semantik Çakışma & `$/task` Ekonomisi MVP (`faz2/demo_real_git_mvp.py`)

Elle dosya yolu girilen simülatör seviyesinden çıkılarak, gerçek çok-dallı bir Git deposu (`faz2/sample_billing_repo`) üzerinde **Git 2.49 `git merge-tree --write-tree`** ve **Python `ast` sembol/çağrı grafiği** motoru (`faz2/git_ast_engine.py`, `faz2/repo_preflight_pipeline.py`) canlı doğrulanmıştır:

| Gerçek Git Senaryosu | Aday Dal vs. Aktif Ajan Dalları | Klasik Dosya Kilidi / `git merge` Ne Yapardı? | GADAgent-Gate (`git merge-tree` + Python `ast` + System 1) Kararı | Gerçek `$/task` Maliyet Etkisi |
| :--- | :--- | :--- | :--- | :--- |
| **Vaka 1 · Aynı Dosya, Ayrık AST Fonksiyonları** | `cand-1/invoice-fmt` vs `agent-beta/tax-rounding` *(ikisi de `src/billing/calculator.py` içinde)* | **Yanlış Pozitif Engel:** Dosya adı kesiştiği için ajanı gereksiz yere bloklardı | **`AUTO_ROUTE_PARALLEL_SMALL_MODEL`** · AST farklı fonksiyonları (`format_invoice_line` ≠ `calculate_tax`) ve temiz 3-yönlü `git merge-tree` (`exit=0`) kanıtladı → **TRIZ #1 Bölümleme** ile kilidi açtı | `$0.02869 → $0.000780` (**`%97.28` tasarruf**) |
| **Vaka 2 · Farklı Dosya, Görünmez İmza Kırılması** | `cand-2/express-checkout` (`checkout.py`) vs `agent-alpha/jwt-audience` (`token_service.py`) | **Sessiz Üretim Hatası:** Dosya kesişimi `[]` ve `git merge` temiz (`0`) olduğu için hatayı kaçırırdı | **`HITL_TECH_LEAD_REQUIRED`** · AST Çağrı Grafiği `checkout.py:6` ve `:11`'deki 1-argümanlı `verify_jwt(raw_token)` çağrısının yeni `verify_jwt(token, audience)` imzasıyla kırıldığını yakaladı + **CPC `G06F8/71` Patent Transferi (`US10817269B2`, `US11163547B2`)** | `$0.06708 → $0.000027` (**`%99.96` tasarruf**) |
| **Vaka 3 · Doğrudan 3-Yönlü Merge & Sembol Çarpışması** | `cand-3/jwt-ttl` vs `agent-alpha/jwt-audience` (`token_service.py::verify_jwt`) | Kod üretildikten sonra merge çakışması patlar, harcanan tüm LLM tokenları çöpe giderdi | **`HITL_TECH_LEAD_REQUIRED`** · `git merge-tree` içerik çakışması + aynı AST sembol çarpışması başlamadan yakalandı + **TRIZ 39×39 & CPC Patent Transferi** | `$0.05924 → $0.000027` (**`%99.95` tasarruf**) |

- **Toplam İş Yükü Ekonomisi (`faz2/real_git_mvp_report.json`):** Yönlendirmesiz Frontier Baseline **`$0.15501`** iken GADAgent-Gate ile **`$0.000834`** (**Net Tasarruf: `%99.46`**, gerçek API harcaması Free Tier üzerinde **`$0.00`**).
- **Ajan Entegrasyonu (4 Araçlı Stdio MCP Sunucusu — `faz2/patent_mcp_server.py`):** Cursor, Claude Code veya Antigravity doğrudan `preflight_check_git_branch`, `analyze_ast_branch_conflicts`, `search_patents_live` ve `resolve_triz_and_scan_patents` araçlarını çağırabilir.

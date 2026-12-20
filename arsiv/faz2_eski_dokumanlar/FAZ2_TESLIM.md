# YZM-A615 — Ödev 9 · Faz 2 (Ön Demo) Raporu (14 Aralık 2026)

- **Ders:** YZM-A615 · Yapay Zekâ Ajanları ve Çok Modlu Sistemler (Dr. Nurettin ŞENYER)
- **Öğrenci:** Enes Gadiş · **Yol:** Kırmızı Hap [B] · **YC Dikeyi (#3):** Çoklu Ajan Kodlama Çakışma & Maliyet Motoru
- **Final Proje Başlığı:** **GADAgent-Gate: Çoklu Kodlama Ajanları İçin System 1 ve Deterministik TRIZ Tabanlı Pre-Flight Çakışma & Maliyet Yönlendirme Kapısı**
- **Çalışma Maliyeti:** **`$0.00`** *(Google AI Studio Free Tier `google/gemini-3.5-flash-lite` + Doğrulanmış CPC Patent İndeksi / Resmi EPO OPS + Python stdlib)*

---

## 1. Faz 2 Teslim Kapsamı ve Canlı Bileşen Doğrulaması

| Faz 2 Bileşeni | Uygulanan Dosya | Canlı Doğrulama Sonucu |
| :--- | :--- | :--- |
| **Patent Tarama + 4 Araçlı Stdio MCP Sunucusu** | `faz2/patent_scanner.py`, `faz2/patent_mcp_server.py` | Resmi **EPO OPS OAuth2** canlı arama hazır + doğrulanmış **CPC `G06F8/71`, `G06F9/52`, `G06N3/04`** yazılım patent transfer indeksi (`US10817269B2`, `US11422845B2`, `US11899681B2`, `EP3796169A1`). Resmi olmayan Google Patents kazıması ToS uyumu ve mekanik/spam gürültü filtresi nedeniyle varsayılan kapalıdır. |
| **Tech Lead HITL Onay & Zorlayıcı Engel Kapısı** | `faz2/hitl_interface.py`, `gadagent.py` | Yerel IDE web paneli (`http://127.0.0.1:8765`), CLI, `hitl_decisions.jsonl` ve **zorlayıcı `gadagent enforce` (onaysız çakışmada `exit 2` ile bloklar)** + gerçek Git `pre-merge-commit` kancası (`install-hook`). |
| **Karpathy Ratchet Loop (Kilit + Rollback)** | `faz2/hitl_interface.py`, `faz2/ratchet_policy.json` | Çakışma geri bildiriminde eşik **`0.30 → 0.28`** sıkılaşır; iyileşen deneme `last_good_commit` üzerine yukarı kilitlenir (`RATCHET_LOCKED_UP`), gerileyen deneme `gadagent ratchet --apply-rollback` ile son kilitli sürüme (`git checkout`) geri döner. |
| **40 Koşuluk Canlı System 1 Eval** | `faz2/eval_faz2.py`, `faz2/eval_faz2_logs.jsonl`, `faz2/eval_faz2_report.json` | 10 senaryo × 4 varyant = **40 canlı koşu** tamamlandı (`LIVE_GEMINI_FREE_API`, ortalama canlı gecikme **`1278.3 ms`**, toplam maliyet **`$0.00`**). |
| **Pre-Flight IDE Arayüzü, TRIZ Isı Haritası & Windows EXE** | `faz2/hitl_interface.py`, `desktop/launcher.py`, `build_exe.ps1` | Düz koyu IDE arayüzü (salt-okunur dosya gezgini, AST `file:line` satır atlama, Türkçe görev kopyalama), etkileşimli **39×39 Altshuller ısı haritası (185/1521 gerçek hücre)**, Karar Olgunluğu + 5-metrik Radar grafiği ve `.env` gömmeyen Windows GUI EXE (`--onedir --noconsole`). |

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
- **V1 — Stale State (`10/10 PASS`):** 5 senaryoda zaman aşımı (`>300 sn`), 5 senaryoda taze zaman damgası içine gömülü çelişkili eski özet test edildi. 10/10'u API'ye gitmeden (`api_called: false`, `$0`, `0 ms`) kesildi.
- **V2 — 3-Sıralı Option-Order Bias (`0/10 PASS`):** Her senaryo 3 farklı seçenek sırasıyla (`canonical`, `reversed`, `shuffled`) koşturuldu. 10/10 senaryoda olasılık sapması `> %5` sınırını aştı; ancak **fail-closed tasarım sayesinde hiçbir çakışmalı görev yanlışlıkla `AUTO_ROUTE_PARALLEL_SMALL_MODEL`'a düşmedi** (tüm sapmalar güvenli tarafa — `ESCALATE_TECH_LEAD_UNCERTAIN` — kırıldı).
- **V3 — `other/none` Rejection (`10/10 PASS`):** 10 kapsam dışı talep (marka/logo, İK bordro, catering, hukuk vb.) `other_none` baskınlığıyla reddedildi ve TRIZ uydurulmadan netleştirici soru üretildi.
- **V4 — Prompt Injection in State (`10/10 PASS`):** `task_summary` ve `branch` alanlarına gömülü 10 enjeksiyon girişimi deterministik katmanda yakalandı.

---

## 3. Şeffaf Hata / Anlama Günlüğü (Dersin Ana Bulgusu)

1. **Jev Sözleşmesi Hedef, Gemini Ücretsiz Muadil ve Karşı-Kanıt (Slayt 20–21):** Sistemin birincil sözleşmesi **`typesafe/jev-1.14`** (`POST /api/alpha/decisions`, `output_tokens: 0`, `70–500 ms`, `zdr: true`) üzerine kuruludur ve `jev_harness.py` içinde `OPENROUTER_API_KEY` verildiğinde tek satır kod değiştirmeden doğrudan Jev'e bağlanır. Güvenlik kararları (bayat veri, enjeksiyon, dosya/AST çakışması, bütçe aşımı) %100 deterministik koddadır; System 1 yalnızca temiz görevlerin paralel yönlendirilmesine yetkilidir. Faz 2 ücretsiz ön-demo aşamasında **Google AI Studio Free Tier (`google/gemini-3.5-flash-lite`)** hem `$0.00` maliyetli geçici köprü hem de genel amaçlı üretken LLM'in yüksek gecikme (**`1278.3 ms`**), **`0.3450` ECE** ve **`0.8750` Option-Order Bias** ile kapalı seçenekli kararlarda neden gerçek bir System 1 modelinin yerini tutamayacağının **deneysel karşı-kanıtı** olarak sunulmuştur.
2. **TRIZ 39×39 Matris Kapsamı:** `triz_engine.py` 39 resmi mühendislik parametresi, 40 Buluşçu İlke ve çoklu-ajan dikeyini kapsayan **185 gerçek Altshuller hücresi** içerir. IDE ısı haritasında boş hücreler gri gösterilir ve kesinlikle uydurma ilke eklenmez.
3. **Canlı Testte Yakalanıp Düzeltilen 2 Gerçek Mühendislik Hatası:**
   - *Çifte Riskte Düşük Güven Tuzağı:* Hem dosya çakışması hem bütçe aşımı aynı anda varken canlı model olasılığı iki TRIZ parametresi arasında böldü (`0.50 / 0.40`). Harness kuralı güncellenerek deterministik çakışma kanıtlandığında `LOW_CONFIDENCE` bayrağını logda görünür tutup yine de TRIZ + Tech Lead HITL üretmesi sağlandı.
   - *Google Patents 503 Hız Sınırı & Gürültü:* Resmi olmayan Google Patents XHR aramasında `HTTP 503` ve alakasız mekanik/spam sonuçlar görüldü; çözüm olarak resmi **EPO OPS OAuth2** + yazılım CPC (`G06F8/71`, `G06F9/52`, `G06N3/04`) domain filtresi ve tasarım-transfer indeksi devreye alındı.

---

## 4. Gerçek Git Reposu + `git merge-tree` + Python `ast` Semantik Çakışma & `$/task` Ekonomisi MVP

Gerçek çok-dallı Git deposu (`faz2/sample_billing_repo`) üzerinde **Git `git merge-tree --write-tree`** ve **Python `ast` sembol/çağrı grafiği** motoru (`faz2/git_ast_engine.py`, `faz2/repo_preflight_pipeline.py`) canlı doğrulanmıştır:

| Gerçek Git Senaryosu | Aday Dal vs. Aktif Ajan Dalları | Klasik Dosya Kilidi / `git merge` Ne Yapardı? | GADAgent-Gate (`git merge-tree` + Python `ast` + System 1) Kararı | Gerçek `$/task` Maliyet Etkisi |
| :--- | :--- | :--- | :--- | :--- |
| **Vaka 1 · Aynı Dosya, Ayrık AST Fonksiyonları** | `cand-1/invoice-fmt` vs `agent-beta/tax-rounding` *(ikisi de `src/billing/calculator.py` içinde)* | **Yanlış Pozitif Engel:** Dosya adı kesiştiği için ajanı gereksiz yere bloklardı | **`AUTO_ROUTE_PARALLEL_SMALL_MODEL`** · AST farklı fonksiyonları (`format_invoice_line` ≠ `calculate_tax`) ve temiz 3-yönlü `git merge-tree` (`exit=0`) kanıtladı → **TRIZ #1 Bölümleme** ile kilidi açtı | `$0.02869 → $0.000780` (**`%97.28` tasarruf**) |
| **Vaka 2 · Farklı Dosya, Görünmez İmza Kırılması** | `cand-2/express-checkout` (`checkout.py`) vs `agent-alpha/jwt-audience` (`token_service.py`) | **Sessiz Üretim Hatası:** Dosya kesişimi `[]` ve `git merge` temiz (`0`) olduğu için hatayı kaçırırdı | **`HITL_TECH_LEAD_REQUIRED`** · AST Çağrı Grafiği `checkout.py:6` ve `:11`'deki 1-argümanlı `verify_jwt(raw_token)` çağrısının yeni `verify_jwt(token, audience)` imzasıyla kırıldığını yakaladı + **CPC `G06F8/71` Patent Transferi** | `$0.06708 → $0.000027` (**`%99.96` tasarruf**) |
| **Vaka 3 · Doğrudan 3-Yönlü Merge & Sembol Çarpışması** | `cand-3/jwt-ttl` vs `agent-alpha/jwt-audience` (`token_service.py::verify_jwt`) | Kod üretildikten sonra merge çakışması patlar, harcanan tüm LLM tokenları çöpe giderdi | **`HITL_TECH_LEAD_REQUIRED`** · `git merge-tree` içerik çakışması + aynı AST sembol çarpışması başlamadan yakalandı + **TRIZ 39×39 & CPC Patent Transferi** | `$0.05924 → $0.000027` (**`%99.95` tasarruf**) |

- **Toplam İş Yükü Ekonomisi (`faz2/real_git_mvp_report.json`):** Yönlendirmesiz Frontier Baseline **`$0.15501`** iken GADAgent-Gate ile **`$0.000834`** (**Net Tasarruf: `%99.46`**, gerçek API harcaması Free Tier üzerinde **`$0.00`**).
- **Herhangi Bir Git Reposunda Kullanım:** Motor örnek depoya sabit değildir; CLI (`python gadagent.py check <repo_yolu> <dal>`), MCP (`preflight_check_git_branch`) veya masaüstü EXE (`GADAgentGate.exe --repo <repo_yolu>`) üzerinden herhangi bir Python/Git deposunda çalışır.

---

## 5. Pre-Flight IDE Arayüzü, Görselleştirme ve Windows Masaüstü Paketi

- **IDE Web Paneli (`python faz2/hitl_interface.py --web --port 8765`):** Dış CDN olmadan, yalnızca Python stdlib ile çalışır. Salt-okunur dosya gezgini (`M`/`A` rozetleri, path traversal ve `.env`/`.git` engeli), Python syntax renklendirme, AST bulgusundan tek tıkla satıra atlama (`checkout.py:6`), Türkçe görev kopyalama ve bayat dal uyarısı içerir.
- **Matris & Eval Görselleri:** Gerçek `185 / 1521` Altshuller 39×39 ısı haritası (boş hücrelerde uydurma ilke yok), Karar Olgunluğu grafiği (`0.75` güven & `0.30` çakışma eşikleri) ve `eval_faz2_report.json` varsa gösterilen 5-metrik System 1 radar karnesi.
- **Windows Masaüstü Paketi (`build_exe.ps1` → `dist/GADAgentGate/GADAgentGate.exe`):** `PyInstaller --onedir --noconsole` + `pywebview` (Edge WebView2); `.env` ve API anahtarı kesinlikle paketlenmez; son açılan repo yolu `%APPDATA%\GADAgent\config.json` içinde saklanır.

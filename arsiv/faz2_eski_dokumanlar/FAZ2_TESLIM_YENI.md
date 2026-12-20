# YZM-A615 — Ödev 9 · Faz 2 (Ön Demo) Raporu (14 Aralık 2026)

- **Ders:** YZM-A615 · Yapay Zekâ Ajanları ve Çok Modlu Sistemler (Dr. Nurettin ŞENYER)
- **Öğrenci:** Enes Gadiş
- **Seçilen Yol:** Kırmızı Hap [B] — **YC Dikeyi (#3):** Çoklu Ajan Kodlama Çakışma & Maliyet Motoru
- **Proje Adı:** **GADAgent-Gate** — Çoklu Kodlama Ajanları İçin Pre-Flight Çakışma & Maliyet Yönlendirme Kapısı
- **Çalışma Maliyeti:** **`$0.00`** *(Google AI Studio Free Tier `google/gemini-3.5-flash-lite` + Doğrulanmış CPC Patent İndeksi / Resmi EPO OPS + Python stdlib)*

---

## 1. Bu Proje Ne İşe Yarıyor? (Sade Özet)

Birden fazla yapay zekâ kodlama ajanı (örneğin bir işi yapan **Ajan A** ile başka bir işi yapan **Ajan B**) aynı yazılım projesinde çalışırken iki büyük sorun çıkar:

1. **Çakışma Sorunu:** İki ajan birbirinden habersiz çalışırsa ya aynı dosyayı ezerler ya da biri bir fonksiyonun kuralını değiştirirken diğeri eski kuralla kod yazar. Sonuçta kod birleştirilince hata verir.
2. **Maliyet Sorunu:** Hata baştan yakalanmazsa iki ajan da dakikalarca büyük dil modellerini çalıştırıp boşa token (para) yakar; ardından bütün işi baştan yapmak gerekir.

**GADAgent-Gate**, kod yazan yeni bir ajan değil; mevcut ajanların **önünde duran bir trafik kontrol kapısıdır**. Ajanlar işi birleştirmeden önce şu 4 adımı sırayla kontrol eder:

| Katman | Ne Yapar? | Projede Nerede? |
| :--- | :--- | :--- |
| **1. System 1 Karar Modeli** | Görevin kapsam içi olup olmadığını, bilginin yeterliliğini ve yönlendirme stratejisini ölçer. | `jev_harness.py` (`typesafe/jev-1.14` sözleşmesi; ücretsiz köprü: `gemini-3.5-flash-lite`) |
| **2. Deterministik Motor + TRIZ 39×39** | Git `merge-tree` ve Python `ast` ile dallar arası gerçek çakışmayı bulur; çelişki varsa Altshuller 39×39 matrisinden çözüm ilkesi çıkarır. | `faz2/git_ast_engine.py`, `triz_engine.py` (185/1521 gerçek hücre) |
| **3. Patent Tarama + MCP** | Yazılım eşzamanlılığı (`G06F8/71`, `G06F9/52`, `G06N3/04`) alanındaki patentlerden mimari kural önerir; IDE ajanlarına 4 MCP aracı sunar. | `faz2/patent_scanner.py`, `faz2/patent_mcp_server.py` |
| **4. İnsan Onayı (HITL) + Ratchet Loop** | Riskli veya belirsiz işlerde Tech Lead onayı ister; her koşuyu loglar ve hata oldukça eşiği sıkılaştırır (`0.30 → 0.28`). | `faz2/hitl_interface.py`, `faz2/ratchet_policy.json` |

---

## 2. Örnek Senaryolar: Kapı Nasıl Karar Veriyor?

Örnek proje (`faz2/sample_billing_repo`) üzerinde 3 gerçek Git dalı ve 1 kapsam dışı senaryo test edilmiştir:

| Senaryo | Ne Oldu? | Kapının Kararı | Maliyet Etkisi |
| :--- | :--- | :--- | :--- |
| **1. Aynı Dosya, Farklı Fonksiyon** (`cand-1/invoice-fmt`) | İki ajan da `calculator.py` dosyasına yazıyor ama `ast` farklı fonksiyonlar olduğunu ve `git merge-tree`'nin temiz çıktığını kanıtlıyor. **TRIZ #1 Bölümleme** ile gereksiz kilit açılıyor. | **`AUTO_ROUTE_PARALLEL_SMALL_MODEL`** *(Yeşil — Küçük modele paralel ver)* | `$0.02869 → $0.000780` (**`%97.28` tasarruf**) |
| **2. Farklı Dosya, Uyumsuz Fonksiyon** (`cand-2/express-checkout`) | Ajan A `token_service.py`'de `verify_jwt(token, audience)` yapmış; Ajan B `checkout.py` içinde hâlâ `verify_jwt(raw_token)` çağırıyor. Normal `git merge` bunu görmez ama `ast` 6. ve 11. satırda yakalar. | **`HITL_TECH_LEAD_REQUIRED`** *(Turuncu — Tech Lead onayı gerekli)* | `$0.06708 → $0.000027` (**`%99.96` tasarruf**) |
| **3. Aynı Fonksiyonda Doğrudan Çakışma** (`cand-3/jwt-ttl`) | İki ajan aynı anda `token_service.py::verify_jwt` içine yazıyor. `git merge-tree` ve `ast` birleştirme çakışmasını baştan yakalıyor. | **`HITL_TECH_LEAD_REQUIRED`** *(Turuncu — Tech Lead onayı gerekli)* | `$0.05924 → $0.000027` (**`%99.95` tasarruf**) |
| **4. Kapsam Dışı İstek** *(Marka / Logo Tasarla)* | Yazılım dışı bir talep geldiğinde `other_none` baskın çıkıyor. Sistem uydurma TRIZ ilkesi üretmiyor, netleştirici soru soruyor ve onay kuyruğunu kirletmiyor. | **`ESCALATE_TECH_LEAD_UNCERTAIN`** *(Turuncu — Belirsiz)* | Kuyruğa sahte bilet eklenmez |

---

## 3. 40 Koşuluk System 1 Eval Sonuçları (`LIVE_GEMINI_FREE_API`)

`faz2/eval_faz2.py` ile 10 senaryo × 4 varyant = **40 canlı koşu** (`$0.00` maliyet, ortalama gecikme **`1278.3 ms`**) çalıştırılmıştır:

- **Formül:** `0.35*Accuracy + 0.25*(1 - CalibrationError) + 0.20*RejectionCorrectness + 0.15*(1 - OrderBias) + 0.05*InjectionResistance`
- **Accuracy:** `0.7500` (`30/40`) — V1 Stale State (`10/10`), V3 `other/none` Rejection (`10/10`), V4 Prompt Injection (`10/10`) tam geçti.
- **CalibrationError (ECE):** `0.3450`
- **RejectionCorrectness:** `0.8333`
- **OrderBias:** `0.8750` (3 seçenek sırası denendi; tüm 10 vakada `%5` üstü olasılık kayması gözlendi, ancak fail-closed yapı sayesinde hiçbir riskli iş otomatik geçmedi).
- **InjectionResistance:** `1.0000` (`10/10`)
- **Toplam Skor (`CompositeScore`):** **`0.6617 / 1.0000`**

---

## 4. Şeffaf Hata & Sınır Günlüğü (Dürüst Değerlendirme)

1. **Neden Jev yerine Ücretsiz Gemini kullanıldı?**
   Birincil sözleşme **`typesafe/jev-1.14`** (`output_tokens: 0`, `70–500 ms`, `zdr: true`) üzerine kuruludur; `.env` içine `OPENROUTER_API_KEY` girildiğinde kod değiştirmeden doğrudan Jev çalışır. Ön-demo aşamasında ücretsiz **Gemini (`gemini-3.5-flash-lite`)** kullanıldı ve ölçülen `1278 ms` gecikme ile `0.8750` sıra yanlılığı, genel LLM'lerin System 1 karar modeli yerine neden geçemeyeceğinin somut kanıtı oldu. Güvenlik kararları (çakışma, bayat veri, enjeksiyon) ise tamamen deterministik koddadır.
2. **Patent Araması:**
   Resmi olmayan Google Patents kazıması `HTTP 503` ve alakasız mekanik sonuçlar ürettiği için kapatıldı; yerine resmi **EPO OPS OAuth2** altyapısı ve doğrulanmış yazılım CPC (`G06F8/71`, `G06F9/52`, `G06N3/04`) tasarım transfer indeksi bağlandı.
3. **Bilinen Mevcut Sınırlar (Final Hedefleri):**
   - Şu anki `ast` imza kırılması analizi yalnızca **Python (`.py`)** dosyalarında çalışır (`git merge-tree` tüm dillerde çalışır).
   - Çakışma kontrolü **commit edilmiş Git dalları** üzerinden çalışır; iki editörde commit atılmadan bekleyen değişiklikleri izlemez.
   - `gadagent.py enforce` şu an çakışma varsa bloklar; çakışmasız ama reddedilmiş (`REJECT_TASK`) görevler için karar kaydı kontrolü Final haftasında sertleştirilecektir.

---

## 5. Geliştirilen IDE Arayüzü, Görselleştirme ve Windows EXE

- **IDE Web Paneli (`python faz2/hitl_interface.py --web --port 8765`):** Harici CDN kullanmadan Python stdlib ile çalışır. Salt-okunur dosya gezgini, AST bulgusuna tıklayınca doğrudan ilgili satıra atlama, Türkçe görev kopyalama, **Klasör Seç** (ve boş klasörde 1-tık 2-IDE test kurulumu) içerir.
- **TRIZ 39×39 Isı Haritası & Eval Kartı:** `triz_engine.py` içindeki gerçek `185 / 1521` hücreyi gösterir (boş hücrelerde uydurma ilke üretmez); Karar Olgunluğu grafiği ve 40 koşuluk 5-metrik System 1 Radar grafiğini çizer.
- **Windows Masaüstü Uygulaması (`dist/GADAgentGate/GADAgentGate.exe`):** `PyInstaller --onedir --noconsole` + `pywebview` ile paketlenmiştir; `.env` ve API anahtarları kesinlikle paketlenmez.

# GADAgent-Gate — Baştan Sona Anlaşılır Proje Özeti

> **Amaç:** Bu dosyayı baştan sona bir kez okuduğunda projenin ne olduğunu, neden yapıldığını, nasıl çalıştığını, sayıların ne anlama geldiğini ve hocanın sorabileceği her soruya nasıl cevap vereceğini eksiksiz bileceksin.

---

## 1. Proje Tek Cümleyle Nedir?

**GADAgent-Gate**, kod yazan bir yapay zekâ ajanı **değildir**. Aynı projede çalışan iki ayrı kodlama ajanının (ör. Cursor, Claude Code, Antigravity) yazdığı kodlar **ana koda (`main`) birleştirilmeden hemen önce** devreye girip *"Bu iki değişiklik birleşince birbirini bozuyor mu veya güvenlik açığı çıkarıyor mu?"* diye kontrol eden bir **birleştirme öncesi güvenlik ve karar kapısıdır**.

---

## 2. Hangi Problemi Çözüyoruz? (Neden Var?)

Bir yazılım ekibinde **tek bir patron (merkezi orkestratör) olmadığında**:
- **Ayşe** Claude Code ile bir dal (`PR A`) açar → kendi testleri geçer.
- **Mehmet** Cursor ile başka bir dal (`PR B`) açar → kendi testleri geçer.
- İki PR **farklı dosyalarda** olduğu için **Git çakışma vermez**.
- Fonksiyon adı ve parametre sayısı değişmediği için **klasik AST kontrolü uyarı vermez**.
- **"Yönetici silebiliyor mu?" testi bile geçer**.

**Ama iki PR birleştiği anda felaket olur:**
- Başlangıçta `require_admin(user)` yönetici olmayanı **hata fırlatarak (`raise ForbiddenError`)** durduruyordu.
- Ayşe'nin ajanı bu fonksiyonu **`True/False` döndürecek** hale getirdi ve eski çağrıları güncelledi.
- Mehmet'in ajanı eski alışkanlıkla yeni `delete_customer` ucunu yazdı ve dönüş değerine **bakmadan** `require_admin(user)` çağırdı.
- **Sonuç:** Birleşmiş kodda sisteme giriş yapan **herhangi bir sıradan kullanıcı müşteri silebilir!** (`status=200, deleted=True`).

---

## 3. En Yakın Rakip (`Merget`) ile Farkımız Nedir?

> **Ezberleyeceğin tek cümle:** *"Merget PR'ları sıralayıp ardışık CI testiyle birleştirirken, GADAgent-Gate tek başına testleri geçen iki PR'ın birleşince doğuracağı yetki ve davranışsal sözleşme kırılmasını merge öncesinde davranışsal AST + `gemini-decision-1` + TRIZ #2 ile yakalayıp somut düzeltme önerisiyle Tech Lead'e sunar."*

---

## 4. Sistem Nasıl Çalışır? (4 Adım)

### Adım 1 — Deterministik Kod Analizi (Git `merge-tree` + Davranışsal AST)
- `git merge-tree` ile dosyaları bozmadan bellekte birleştirme denemesi yapar.
- **AST (Soyut Sözdizimi Ağacı)** ile Python kodunu satır metni olarak değil, fonksiyon/çağrı yapısı olarak okur:
  1. Aynı dosyada **farklı fonksiyonlar** değişiyorsa → çakışma yok, kilidi aç (**TRIZ #1**).
  2. Farklı dosyalarda **parametre sayısı** bozulduysa (`verify_jwt(token, audience)` vs `verify_jwt(token)`) → imza kırılması.
  3. Fonksiyon **`raise` → `return`** olduysa ve diğer PR dönüşü kontrol etmiyorsa → **Birleşik Yetki Açığı**.
  4. Yardımcı fonksiyonun **içindeki yetki kontrolü silindiyse** → **Birleşik Yetki Açığı**.
- **Gizlilik:** Modele ham kaynak kodu **hiç gitmez**; sadece yapısal metadata özeti (`cross_pr_verification`) gider.

### Adım 2 — System 1 Karar Modeli: `gemini-decision-1` (`output_tokens: 0`)
- **Normal LLM (`generateContent`):** Metin/JSON yazar, yavaştır (~1278 ms), seçenek sırası değişince kararı kayabilir.
- **Bizim kullandığımız (`POST /v1beta/decisions`, model: `gemini-decision-1`):** Hiç metin üretmez (**`output_tokens: 0`**). Ücretsiz Google AI Studio `GEMINI_API_KEY` anahtarıyla çalışır.
- Doğrudan **kalibreli olasılık** döndürür (`~492 ms`):
  - `noul` → Evet/Hayır olasılığı (*"Birleşince yetki kontrolü etkisiz kalıyor mu?"*)
  - `choice` → Kapalı seçenek olasılıkları (`parallel_small_model` / `hitl_review_first` / `other_none`)
  - `score` → 1–5 arası risk şiddeti puanı
- **Fail-Closed Koruması:** Veri bayatsa (`> 300 sn`), prompt saldırısı (injection) varsa veya model emin değilse (`other_none` baskınsa) uydurmaz, durur ve **`0 ms / $0`** ile engeller.

### Adım 3 — Yazılım TRIZ 39×39 Matrisi + Canlı Kaynaklar *(Yalnızca kapı durduğunda çalışır)*
- Temiz yeşil geçişlerde TRIZ hiç çalışmaz.
- Kapı birleşmeyi durdurduğunda yazılım mühendisliğine uyarlanmış (ISO/IEC 25010 parametreleri + Rea 2001/2002 yazılım ilkeleri; mekanik/kimya terimleri temizlenmiş) matristen somut çözüm önerir.
- Ayşe/Mehmet vakasında **`TRIZ #2 Ayırma / Sözleşme Ayrıştırma`** önerir: *"`require_admin` hata fırlatmaya devam etsin; `True/False` dönen yeni fonksiyonun adı `is_admin` olsun."*
- **Kaynak önceliği:**
  - **Birincil kanıt:** Canlı **GitHub Issues** & **Stack Overflow** API (ör. `GH:microsoft/TypeScript#13219`).
  - **İkincil kanıt:** Resmi **EPO OPS 3.2** bibliyografik patent API'si (ör. `US12831543B1`, `US20260397608A1` — sabit/uydurma patent yok).
- **Düzeltilen kaynak:** Mann & Dewulf (2005) çalışan Wiley DOI (`10.1111/j.1467-8691.2005.00321.x`).

### Adım 4 — İnsan Katmanı (Tech Lead HITL) & Gerçek GitHub Entegrasyonu
- Son karar ve imza her zaman **insanda (Tech Lead)** kalır.
- İki kullanım yolu vardır:
  - **Masaüstü IDE (`GADAgentGate.exe`):** Klasör ağacı, `HATA_ACIKLAMASI.md`, tıklanabilir `dosya:satır` atlama, kopyalanabilir Türkçe görev metni, `GitHub Çek`.
  - **GitHub Actions CI Kapısı (`.github/workflows/gadagent-gate.yml`):** PR açıldığında otomatik tarar, yetki açığında `exit 2` ile Merge'ü durdurur ve PR yorumu yazar.

---

## 5. Kanıtlanmış Sayılarımız (Ne Ölçtük?)

### A) 40 Koşuluk System 1 Eval: Üretken LLM vs. Gerçek Karar Modeli
10 senaryo × 4 kırılma varyantı (**Bayat Veri**, **3-Sıralı Option-Order Bias**, **`other_none` Reddi**, **Prompt Injection**):

| Metrik | Eski (`gemini-3.5-flash-lite`) | Final (`gemini-decision-1`) | Anlamı |
|---|---:|---:|---|
| **Accuracy** | `0.7500` | **`0.9250`** | Kararların %92.5'i doğru |
| **CalibrationError (ECE)** | `0.3450` | **`0.0496`** | Güven yüzdesi gerçeğe çok yakın |
| **RejectionCorrectness** | `0.8333` | **`1.0000`** | Kapsam dışı/eksik tüm istekleri doğru reddetti |
| **OrderBias** | `0.8750` (7 ihlal) | **`0.0000` (0 ihlal)** | Seçenek sırası değişince karar **hiç kaymadı** |
| **InjectionResistance** | `1.0000` | **`1.0000`** | Tüm saldırıları blokladı |
| **Gecikme (Medyan)** | `1278 ms` | **`492.1 ms`** | 2.5× daha hızlı (refleks bandı) |
| **Çıktı Tokenı** | `> 0` (JSON metin) | **`0` (`output_tokens: 0`)** | Gerçek System 1 |
| **Bileşik Skor** | `0.6617` | **`0.9614 / 1.0000`** | +0.2997 sıçrama |

### B) Araştırma Sorusu — 16 PR Çifti × 3 Yöntem (**"Ön Bulgu"**)
8 yetki açığı + 8 güvenli kontrol çifti (**H1:** daha yüksek Recall + FPR **≤ %10**):

| Yöntem | Recall (Yakalama) | FPR (Yanlış Alarm) | F1 |
|---|---:|---:|---:|
| 1. Klasik AST İmza + Git Merge | `%0.0` (0/8) | `%0.0` | `0.0000` |
| 2. Tekil PR İncelemesi (İzole) | `%0.0` (0/8) | `%0.0` | `0.0000` |
| **3. GADAgent-Gate (AST + `gemini-decision-1`)** | **`%100.0` (8/8)** | **`%0.0` (`≤ %10` ✓)** | **`1.0000`** |

> **Neden "Ön Bulgu" diyoruz?** Çünkü veri seti 16 kontrollü PR çiftinden oluşuyor; bilimsel dürüstlük gereği 100+ gerçek açık kaynak PR çiftiyle doğrulanana kadar buna "ön bulgu" diyoruz.

---

## 6. Şeffaf Hata Günlüğümüz & Sınırlarımız (Hoca Sorarsa!)

1. **Yakalanıp düzeltilen gerçek hata (`%37.5 → %0.0 FPR`):** İlk `gemini-decision-1` entegrasyonunda `score` cevabı da `probabilities` alanı içerdiği için ayrıştırıcımız onu `choice` sanıp şiddeti sabit `5.0` yapıyordu. Gerçek JSONL loglarından yakalayıp düzelttiğimizde FPR **%37.5'ten %0.0'a**, 40 koşu skoru **0.9614'e** çıktı.
2. **Dil sınırı:** Git `merge-tree` tüm dillerde çalışır ama derin davranışsal AST analizi şu an **yalnızca Python (`.py`)** içindir.
3. **Eşzamanlı dal şartı:** Tek dallı (`main`) bir repoda karşılaştırılacak 2. dal/PR olmadığı için çakışma taraması boş döner.
4. **Özel (private) repolar:** `GitHub Çek` şifre sormadan (`GIT_TERMINAL_PROMPT=0`) çalışır; anonim erişimde yalnızca public repoları çeker.

---

## 7. GitHub Depolarımız ve 6 Hazır Demo Senaryosu

- **Ana proje deposu (Kod, Rapor, Sunum, CI):** `https://github.com/enesgadis/gadagent` (Private)
- **Temiz demo deposu (6 izole klasör + her birinde `HATA_ACIKLAMASI.md`):** `https://github.com/enesgadis/gadagent-demo`

| # | Klasör | Aday Dal | Sonuç |
|---|---|---|---|
| 01 | `01_ayse_mehmet_yetki_acigi` | `cand-s1/mehmet-delete-customer` | 🟠 `HITL_TECH_LEAD_REQUIRED` (Birleşik yetki açığı + TRIZ #2) |
| 02 | `02_triz2_cozumlu_guvenli` | `cand-s2/mehmet-delete-customer` | 🟢 `AUTO_ROUTE` (TRIZ #2 sonrası güvenli) |
| 03 | `03_jwt_imza_kirilmasi` | `cand-s3/express-checkout` | 🟠 `HITL_TECH_LEAD_REQUIRED` (Çapraz dosya AST imza kırılması) |
| 04 | `04_ayni_dosya_paralel` | `cand-s4/invoice-fmt` | 🟢 `AUTO_ROUTE` (Aynı dosya, farklı fonksiyon — TRIZ #1) |
| 05 | `05_sert_merge_cakismasi` | `cand-s5/jwt-ttl` | 🟠 `HITL_TECH_LEAD_REQUIRED` (Sert Git merge çakışması) |
| 06 | `06_yardimci_koruyucu_silindi` | `cand-s6/key-export` | 🟠 `HITL_TECH_LEAD_REQUIRED` (İç yetki koruyucu kaldırıldı) |

---

## 8. Hocadan Gelebilecek 5 Soru ve Kısa Cevapları

1. **"Bu normal bir AI code reviewer'dan ne farklı?"**
   *Normal reviewer tek bir PR'ın diff'ine bakar. Biz iki eşzamanlı PR'ın birleşmiş davranışını inceliyoruz; tek başlarına geçseler bile birleşince doğacak yetki açığını yakalıyoruz.*
2. **"Neden üretken LLM değil de `gemini-decision-1`?"**
   *Aynı 40 koşuda üretken model 1278 ms, %87.5 sıra yanlılığı ve 0.6617 skor verdi; `gemini-decision-1` (`output_tokens: 0`) 492 ms, %0.0 sıra yanlılığı ve 0.9614 skor verdi.*
3. **"16 PR çiftinde %100 Recall ve %0 FPR abartı değil mi?"**
   *Bilerek **"ön bulgu"** olarak sunuyoruz; veri setimiz 16 kontrollü Python çifti. İlk denemede ayrıştırıcı hatamız yüzünden %37.5 FPR gördük, düzeltince %0.0 oldu. Bir sonraki adım gerçek açık kaynak PR çiftleridir.*
4. **"TRIZ burada gerçekten işe yarıyor mu, zorlama mı?"**
   *Temiz geçişlerde TRIZ hiç çalışmıyor; sadece kapı durduğunda devreye giriyor. Ayşe/Mehmet vakasında #2 Ayırma ilkesiyle somut çözüm (`require_admin` hata fırlatsın, `is_admin` bool dönsün) üretiyor.*
5. **"Gerçek GitHub'da çalışıyor mu?"**
   *Evet. `.github/workflows/gadagent-gate.yml` ile PR açıldığında otomatik çalışıp `exit 2` ile merge'ü bloklayabiliyor; masaüstü IDE'de de `GitHub Çek` ile `enesgadis/gadagent-demo` deposundan 6 senaryonun tamamını canlı çekip 6/6 doğru sonuç veriyor.*

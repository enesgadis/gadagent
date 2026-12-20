# YZM-A615 Final Sunumu — Okuma Metni (10–12 Dakika)

> **Not:** Bu metin yalnızca senin telefondan veya notlardan okuman içindir; slaytlarda yer almaz.

---

## Slayt 1 — Kapak (30 sn)
"Merhaba hocam, arkadaşlar. Ben Enes Gadiş. Kırmızı Hap yolunda geliştirdiğim **GADAgent-Gate** projesinin final sunumunu yapacağım. 17 Aralık değerlendirmemiz doğrultusunda projeyi daraltıp keskinleştirdik: **tek başına güvenli olan ama birleştiğinde yetki açığı doğuran çoklu ajan PR çiftlerini merge öncesi yakalayan, TRIZ #2 ile çözüm önerip son kararı Tech Lead'e bırakan bir kapı** kurduk."

## Slayt 2 — Problem: Ortak Sahip Eksikliği ve Ayşe / Mehmet Vakası (1.5 dk)
"Farklı geliştiriciler ortak bir üst orkestratör olmadan Cursor, Claude Code ve Antigravity ile aynı depoya paralel PR açtığında bu PR'ların ortak bir sahibi olmuyor.

Uç örneğimiz **Ayşe ve Mehmet vakası**:
- Başlangıçta `require_admin(user)` yönetici olmayanda hata (`ForbiddenError`) fırlatıyor.
- **Ayşe (PR A)** fonksiyonu `True/False` döndürecek şekilde güncelliyor ve mevcut tüm çağrıları düzeltiyor. Tek başına güvenli, testleri geçiyor.
- **Mehmet (PR B)** aynı gün eski davranışa güvenerek `delete_customer` uç noktası ekliyor ve dönüş değerine bakmadan `require_admin(user)` çağırıyor. Tek başına onun testi de geçiyor.
- İki PR farklı dosyalarda olduğu için **Git çakışma görmüyor**, fonksiyon adı ve parametre sayısı değişmediği için **klasik AST 0 uyarı veriyor**, 'Yönetici silebiliyor mu?' testi bile geçiyor.
- Ama birleştikleri anda giriş yapmış **herhangi bir sıradan kullanıcı müşteri silebiliyor**."

## Slayt 3 — Rakip Konumlandırması: Merget Farkı (45 sn)
"En yakın rakip **Merget** ile farkımızı tek cümleyle şöyle özetliyoruz: **Merget PR'ları sıralayıp ardışık CI testiyle birleştirirken, GADAgent-Gate tek başına testleri geçen iki PR'ın birleşince doğuracağı yetki ve davranışsal sözleşme kırılmasını merge öncesinde davranışsal AST + `gemini-decision-1` + TRIZ #2 ile yakalayıp somut düzeltme önerisiyle Tech Lead'e sunar.**"

## Slayt 4 — 4 Katmanlı Mimari ve GitHub Entegrasyonu (1.5 dk)
"Kapının akışı tam dört adımdan oluşuyor:
1. **Kod Analizi (Git + Davranışsal AST):** PR A'nın `raise → return` değiştirdiği yetki fonksiyonunu PR B'nin kontrolsüz çağırdığını bulur ve ham kod göndermeden yapısal sözleşme özetini çıkarır.
2. **Gemini Decision (`gemini-decision-1`, `output_tokens: 0`):** *'Bu iki değişiklik birleşince yetki kontrolü etkisiz kalıyor mu?'* sorusuna metin üretmeden kalibreli olasılık verir.
3. **Yazılım TRIZ Matrisi & Kaynaklar:** Yalnızca kapı durduğunda çalışır. 39 parametre (ISO 25010) ve 40 ilkenin tamamı (Rea 2001/2002) mekanik/kimya terimlerinden arındırıldı, `(39, 27)` hücresi yazılım ilkelerine uyarlandı ve Mann (2005) DOI'si `00321.x` olarak düzeltildi. Kaynaklarda **GitHub Issues ve Stack Overflow ana kanıt**, resmi **EPO OPS patentleri ikincil kanıt** olarak çalışır.
4. **Tech Lead & Gerçek GitHub Entegrasyonu:** Hem masaüstü `GADAgentGate.exe` IDE'mizde 5 hazır senaryo + canlı **GitHub PR Çek** özelliği var, hem de `.github/workflows/gadagent-gate.yml` ile gerçek GitHub PR'larında Merge butonunu `exit 2` ile bloklayıp PR yorumu yazabiliyor."

## Slayt 5 — Canlı Demo: Ayşe / Mehmet 3 Adım & Masaüstü IDE (2.5 dk)
*(Terminalde `python C:\gadagent\faz2\demo_ayse_mehmet.py` veya açık olan `GADAgentGate.exe` penceresinde `01 · Ayşe/Mehmet Yetki Açığı` → `Tara`, ardından `02 · TRIZ #2 Çözümlü Güvenli Hal` → `Tara` göster)*
"Şimdi canlı demoda 3 adımı görelim:
- **Adım 1:** PR A ve PR B kendi testlerini ayrı ayrı geçiyor; Git ve klasik AST sıfır uyarı veriyor.
- **Adım 2:** İki dal birleştiğinde sıradan kullanıcı `cust-42` müşterisini siliyor (`status=200, deleted=True`).
- **Adım 3:** Masaüstü IDE'mizde `01 · Ayşe/Mehmet` senaryosunu taradığımızda `gemini-decision-1` `0.99` risk ve `4.84/5` şiddetle birleşmeyi durduruyor, `app/customers.py:6` satırına tıklayınca doğrudan hataya atlıyor ve **TRIZ #2 Ayırma** ilkesiyle *`require_admin` hata fırlatsın, `is_admin` ayrı fonksiyon olsun* diyor. Hemen üstten `02 · TRIZ #2 Çözümlü Güvenli Hal` senaryosuna geçip taradığımızda ise risk `0.01`'e düşüyor ve kapı yeşil onay veriyor."

## Slayt 6 — 40 Koşuluk System 1 Eval: `gemini-3.5-flash-lite` vs. `gemini-decision-1` (1.5 dk)
"Üretken `gemini-3.5-flash-lite`'tan gerçek **`gemini-decision-1`** karar modeline geçtiğimizde 40 koşuluk eval skorumuz **0.6617'den 0.9614'e** sıçradı:
- **Option-Order Bias** %87.5'ten **%0.0'a** (sıfır sapma) indi.
- **Kalibrasyon hatası (ECE)** 0.3450'den **0.0496'ya** düştü, **Rejection Correctness 1.0000** oldu.
- Medyan gecikme **1278 ms'den 492 ms'ye** indi ve **0 çıktı tokenı (`output_tokens: 0`)** tüketti."

## Slayt 7 — 16 PR Çifti × 3 Yöntem (**Ön Bulgu**) ve Şeffaf Hata Günlüğü (1.5 dk)
"Araştırma sorumuz için 8 yetki açığı ve 8 güvenli kontrolden oluşan 16 PR çiftini üç yöntemle denedik ve veri seti ölçeği nedeniyle bunu **ön bulgu** olarak sunuyoruz:
- Klasik AST ve Tekil PR incelemesi 8 açığın tamamını kaçırdı (**%0 Recall**).
- **GADAgent-Gate** ise **8/8 (%100 Recall)** yakalarken, 8 güvenli çiftin tamamına yeşil geçiş vererek **%0.0 yanlış alarm (FPR ≤ %10 hedefi sağlandı, F1 = 1.0000)** elde etti.
- **Şeffaf hata günlüğümüz:** İlk `gemini-decision-1` denememizde `score` yanıtındaki `probabilities` alanını yanlışlıkla `choice` olarak ayrıştırdığımız için güvenli çiftlerde `%37.5` yanlış alarm görmüştük; JSONL loglarından hatayı bulup ayrıştırıcıyı ve `cross_pr_verification` aktarımını düzelttiğimizde FPR `%0.0`'a indi."

## Slayt 8 — Sonuç, Kaynakça ve Soru-Cevap (1 dk)
"Özetle: Ortak orkestratörü olmayan çoklu ajan PR'larında tekil inceleme yetmiyor. `gemini-decision-1` + davranışsal AST + Yazılım TRIZ (#2) + GitHub/Tech Lead kapısı ile bu açıkları refleks hızında (~492 ms) yakalayıp somut çözüm öneriyoruz. Dinlediğiniz için teşekkür ederim, sorularınızı alabilirim."

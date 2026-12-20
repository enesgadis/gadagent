# YZM-A615 Final Sunumu — Okuma Metni (10–12 Dakika)

> **Not:** Bu metin yalnızca senin telefondan veya notlardan okuman içindir; slaytlarda yer almaz. Slayt geçişleri işaretlidir.

---

## Slayt 1 — Kapak (30 sn)
"Merhaba hocam, arkadaşlar. Ben Enes Gadiş. Kırmızı Hap yolunda geliştirdiğim **GADAgent-Gate** projesinin final sunumunu yapacağım. 17 Aralık toplantısında belirlediğimiz daraltılmış odak doğrultusunda projeyi, **tek başına güvenli olan ama birleşince yetki açığı doğuran çoklu ajan PR çiftlerini merge öncesi yakalayan bir karar kapısına** dönüştürdüm."

## Slayt 2 — Problem: Ortak Sahip Eksikliği ve Uç Örnek (1.5 dk)
"Aynı kod deposunda farklı geliştiricilerin tetiklediği Cursor, Claude Code veya Antigravity gibi ajanlar birbirinden habersiz paralel PR açıyor. Bu PR'ların ortak bir sahibi yok.

Somut örneğimiz **Ayşe ve Mehmet vakası**:
- Başlangıçta `require_admin(user)` fonksiyonu yönetici olmayan kullanıcıda `ForbiddenError` fırlatıyor.
- **Ayşe (PR A)** kodu sadeleştirmek için `require_admin` fonksiyonunu hata fırlatmaktan çıkarıp `True/False` döndüren hale getiriyor ve depodaki mevcut tüm çağrıları güncelliyor. Kendi testleri geçiyor.
- Aynı gün **Mehmet (PR B)** eski sözleşmeye güvenerek yeni bir `delete_customer` uç noktası ekliyor ve `require_admin(user)` çağrısının dönüş değerine bakmıyor. Onun testleri de geçiyor.
- İki PR farklı dosyalarda olduğu için **Git çakışma vermiyor**. Fonksiyon adı ve parametre sayısı değişmediği için **klasik AST uyarı vermiyor**. 'Yönetici silebiliyor mu?' testi bile geçiyor.
- Ama iki PR birleştiği anda, sisteme giriş yapmış **sıradan herhangi bir kullanıcı müşteri silebiliyor**."

## Slayt 3 — Rakip Konumlandırması: Merget Farkı (45 sn)
"Bu alanda en yakın rakip **Merget**. Aradaki farkı tek cümleyle şöyle özetleyebiliriz: **Merget PR'ları sıralayıp ardışık CI testiyle birleştirirken, GADAgent-Gate tek başına testleri geçen iki PR'ın birleşince doğuracağı yetki ve davranışsal sözleşme kırılmasını merge öncesinde davranışsal AST + `gemini-decision-1` + TRIZ #2 ile yakalayıp somut düzeltme önerisiyle Tech Lead'e sunar.** Yani yalnızca birleştirme sırası değil, sahip düzeyinde bir güvenlik inceleme kapısı kuruyoruz."

## Slayt 4 — 4 Katmanlı Mimari & Güncellemeler (1.5 dk)
"Kapımız 4 katmandan oluşuyor ve Faz 2'den sonra dört kritik güncelleme yaptım:
1. **System 1 Karar Modeli:** Üretken `gemini-3.5-flash-lite` yerine doğrudan Google'ın yerel **`gemini-decision-1`** karar API'sine (`output_tokens: 0`) geçtim. Metin üretmiyor, doğrudan kalibreli olasılık döndürüyor.
2. **Davranışsal Çapraz-PR AST & Yazılım TRIZ:** Fonksiyonların `raise → return` dönüşümünü ve iç koruyucu kaldırmasını çift yönlü yakalıyor. TRIZ parametreleri ISO 25010 yazılım kavramlarına uyarlandı; burada şeffaf bir not düşeyim: `(39, 27)` gibi hücre indeksleri klasik Altshuller/Mann matris eşleştirmesini koruyor, yazılım analojileriyle yorumlanıyor ve **TRIZ yalnızca kapı durduğunda çalışıyor**. Mann & Dewulf (2005) DOI'si de çalışan `00321.x` bağlantısına düzeltildi.
3. **Önce GitHub Issues / Stack Overflow, İkincil EPO OPS:** Yazılım dikeyinde birincil kanıt olarak canlı GitHub Issues ve Stack Overflow'u, ikincil kanıt olarak resmi EPO OPS patent API'sini bağlıyoruz.
4. **Tech Lead Onay Kapısı (HITL):** Son karar ve imza insanda kalıyor; `gadagent enforce` reddedilen veya yetki açığı taşıyan birleşmeyi `exit 2` ile engelliyor."

## Slayt 5 — Canlı Demo: Ayşe / Mehmet 3 Adım (2.5 dk)
*(Burada terminalde `python C:\gadagent\faz2\demo_ayse_mehmet.py` komutunu veya `GADAgentGate.exe` panelini göster)*
"Şimdi Ayşe ve Mehmet vakasını 3 adımda canlı görelim:
- **Adım 1:** PR A'nın kendi testi geçiyor, PR B'nin kendi testi geçiyor, Git merge-tree temiz, klasik AST 0 uyarı veriyor.
- **Adım 2:** İki dalı gerçekten birleştiriyoruz. Admin olmayan sıradan kullanıcıyla `delete_customer('cust-42')` çağrısı yapıyoruz — bakın sonuç: `status=200, deleted=True`, müşteri veritabanından silindi.
- **Adım 3:** Aynı dal çiftini GADAgent-Gate'ten geçiriyoruz. Kapı `LIVE_GEMINI_DECISIONS_API` (`gemini-decision-1`) ile **HITL_TECH_LEAD_REQUIRED** verip birleşmeyi durduruyor, `app/customers.py:6` satırını işaretliyor ve **TRIZ #2 Ayırma** ilkesiyle şu çözümü öneriyor: *`require_admin` hata fırlatmaya devam etsin, `True/False` dönen yeni fonksiyonun adı `is_admin` olsun.*"

## Slayt 6 — 40 Koşuluk System 1 Eval: Öncesi vs. Sonrası (1.5 dk)
"Peki `gemini-3.5-flash-lite` yerine **`gemini-decision-1`** karar modeline geçmek ne değiştirdi? Aynı 40 koşuluk eval protokolünü canlı olarak yeniden koşturdum:
- Bileşik skor **0.6617'den 0.9223'e** çıktı.
- En çarpıcı sonuç **Option-Order Bias**: Üretken modelde 8 senaryonun 7'sinde seçenek sırası değişince karar kayıyordu (**0.8750**); `gemini-decision-1` ile **sıfır sapma (0.0000)** aldık.
- Kalibrasyon hatası (ECE) **0.3450'den 0.1057'ye** düştü.
- Ortalama gecikme **1278 ms'den 481 ms'ye** indi — tam refleks bandında ve **0 çıktı tokenı (`output_tokens: 0`)** ile."

## Slayt 7 — 16 PR Çifti × 3 Yöntem Kıyaslaması (Ön Bulgu) (1.5 dk)
"Araştırma sorumuz için 8 yetki açığı ve 8 güvenli kontrolden oluşan 16 PR çiftini üç yöntemle kıyasladık. Veri seti 16 çift olduğu için bunu **ön bulgu** olarak sunuyorum:
- Klasik AST imza kontrolü: **%0 Recall** (8 açığın 8'ini de kaçırdı).
- Tekil PR incelemesi: **%0 Recall** (her PR tek başına güvenli olduğu için hepsini kaçırdı).
- **GADAgent-Gate:** **8/8 (%100 Recall, F1 = 0.8421)** yakaladı.
- **Dürüst sınır tespiti:** Yalnızca davranışsal AST sensörü 0/8 yanlış pozitif (%0 FPR) verirken, `gemini-decision-1` ile uçtan uca kapı 8 güvenli çiftin 3'ünde (`N01, N02, N05`) temkinli davranıp `0.30` risk eşiği nedeniyle Tech Lead onayı istedi (**FPR = %37.5**). Yani H1'in yakalama kısmı güçlü biçimde desteklenirken, ≤ %10 FPR hedefi için AST temizken System 1 risk eşiğinin kalibre edilmesi bir sonraki adımımızdır."

## Slayt 8 — Kapanış, Kaynakça ve Soru-Cevap (1 dk)
"Özetle: Çoklu ajan çağında tekil PR incelemesi yetmiyor; birleşik davranışsal sözleşme kapısı gerekiyor. Gerçek `gemini-decision-1` karar modeliyle Option-Order Bias'ı sıfırladık, 481 ms refleks hızına indik, Ayşe/Mehmet açığını uçtan uca yakalayıp TRIZ #2 ile çözüm ürettik ve tüm sınırlamalarımızı şeffafça raporladık. Sorularınızı alabilirim, teşekkürler."

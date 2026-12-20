# YZM-A615 Final Sunumu — Slaytla Eş Zamanlı Konuşma Metni (10–12 Dakika)

> **Kullanım:** Bu metni telefondan okuyabilirsin. Her başlık `FINAL_SUNUM.pptx` içindeki ilgili slaytla birebir aynı sıradadır (`1 / 10` → `10 / 10`). Köşeli parantez içindeki yerler senin ekranda yapacağın tıklamalardır.

---

## Slayt 1 — Kapak · `1 / 10` (30 sn)
"Merhaba hocam, arkadaşlar. Ben Enes Gadiş. Kırmızı Hap yolunda, Dikey 3 kapsamında geliştirdiğim **GADAgent-Gate** projesinin final sunumunu yapacağım.

Özetle şunu söyleyeyim: GADAgent-Gate **kod yazan bir yapay zekâ ajanı değil**. Aynı projede çalışan farklı kodlama ajanlarının — Cursor, Claude Code, Antigravity gibi — ürettiği PR'lar ana koda birleşmeden hemen önce devreye giren bir **güvenlik ve karar kapısı**. Bugün size önce problemi, sonra mimari şemamızı ve maliyet ekonomisini, ardından GitHub üzerinden canlı demomuzu ve test sonuçlarımızı göstereceğim."

---

## Slayt 2 — Problem: Ayşe / Mehmet Vakası · `2 / 10` (1.5 dk)
"Aynı kod deposunda tek bir merkezi orkestratör olmadan farklı geliştiriciler farklı ajanlarla paralel PR açtığında **ortak sahip eksikliği** doğuyor.

Somut örneğimiz **Ayşe ve Mehmet vakası**:
- Başlangıçta `require_admin(user)` fonksiyonu yönetici olmayan kullanıcıyı **hata fırlatarak (`ForbiddenError`)** durduruyor.
- **Ayşe (PR A)** kodu sadeleştirip fonksiyonu `True/False` döndürecek hale getiriyor ve eski çağrıların hepsini güncelliyor. Kendi testleri **geçiyor**.
- **Mehmet (PR B)** aynı gün eski alışkanlıkla `customers.py` içinde yeni bir müşteri silme ucu yazıyor ve dönüş değerine **bakmadan** `require_admin(user)` çağırıyor. Onun testleri de **geçiyor**.
- İki PR farklı dosyalarda olduğu için **Git çakışma vermiyor**. Fonksiyon adı ve parametre sayısı değişmediği için **klasik AST 0 uyarı veriyor**. 'Yönetici silebiliyor mu?' testi bile geçiyor.
- Ama iki PR birleştiği anda, sisteme giriş yapmış **sıradan herhangi bir kullanıcı müşteri silebiliyor**."

---

## Slayt 3 — Rakip Konumlandırması: Merget Farkı · `3 / 10` (45 sn)
"Bu alandaki araçlara baktığımızda Cursor Bugbot gibi tekil inceleyiciler yalnızca kendi PR'ının diff'ine bakıyor, diğer açık PR'ları görmüyor. En yakın rakibimiz olan **Merget** ise PR'ları merge kuyruğuna koyuyor.

Aradaki farkımızı tek cümleyle şöyle özetleyebiliriz: **Merget PR'ları sıralayıp ardışık CI testiyle birleştirirken, GADAgent-Gate tek başına testleri geçen iki PR'ın birleşince doğuracağı yetki ve davranışsal sözleşme kırılmasını merge öncesinde davranışsal AST + `gemini-decision-1` + TRIZ #2 ile yakalayıp somut düzeltme önerisiyle Tech Lead'e sunar.**"

---

## Slayt 4 — Mimari Şema ve Görev Başı Maliyet (`$/task`) · `4 / 10` (1.5 dk)
"Ekranda oklarla bağlı 4 adımlı mimari akışımızı görüyorsunuz:
1. **Git + Davranışsal AST:** Bellekte `git merge-tree` çalıştırır; `raise → return` dönüşümünü, iç koruyucu silinmesini ve imza kırılmasını yakalar. Modele ham kaynak kodu **hiç gitmez**; yalnızca yapısal metadata özeti (`cross_pr_verification`) gider.
2. **`gemini-decision-1` (`output_tokens: 0`):** Google'ın yerel karar API'si (`POST /v1beta/decisions`) metin üretmeden, ortalama ~492 ms refleks hızında `noul`, `choice` ve `score` olasılıkları döndürür. Veri bayatsa veya prompt saldırısı varsa `$0` ile anında durdurur.
3. **Yazılım TRIZ + Kanıt Katmanı:** **Yalnızca kapı durduğunda** çalışır; temiz geçişlerde hiç devreye girmez. 39 parametre ve 40 ilkenin tamamı mekanik/kimya terimlerinden arındırılıp yazılım kavramlarına uyarlandı; Mann (2005) DOI'si çalışan `00321.x` bağlantısına düzeltildi. Birincil kanıt olarak **GitHub Issues ve Stack Overflow**, ikincil kanıt olarak resmi **EPO OPS 3.2** patentleri (`US12831543B1`) çalışıyor.
4. **Tech Lead (HITL) + GitHub CI:** Son imza her zaman insanda; masaüstü EXE veya GitHub Actions ile yetki açığında `exit 2` dönüp birleştirmeyi blokluyor.

Alt solda **maliyet ekonomisi** var: örnek görevde büyük model tekrar koşu maliyeti **$0.06708** iken GADAgent kontrat ön-kontrolü **$0.000027** (%99.96 tasarruf). Canlı Google Free Tier üzerinde ise `gemini-decision-1` **`$0.00` ve `output_tokens: 0`** ile çalışıyor."

---

## Slayt 5 — Canlı Demo: Ayşe / Mehmet 3 Adım · `5 / 10` (1.5 dk)
"Ayşe ve Mehmet vakasını 3 adımda gerçekten çalıştırdık:
- **Adım 1:** PR A ve PR B kendi birim testlerini geçiyor; Git merge-tree temiz, klasik AST 0 uyarı veriyor.
- **Adım 2:** İki dalı gerçekten birleştirip admin olmayan kullanıcıyla `delete_customer('cust-42')` çağrısı yaptığımızda sonuç `status=200, deleted=True` — müşteri veritabanından siliniyor.
- **Adım 3:** Aynı çifti GADAgent-Gate'ten geçirdiğimizde kapı **`HITL_TECH_LEAD_REQUIRED`** (`risk=0.99`, `şiddet=4.84/5`, `exit 2`) ile durduruyor, `app/customers.py:6` satırını işaretliyor ve **TRIZ #2 Ayırma** ile *`require_admin` hata fırlatsın, `is_admin` ayrı fonksiyon olsun* diyor."

---

## Slayt 6 — GitHub Entegrasyonu: `gadagent-demo` (6 Senaryo) · `6 / 10` (2.5 dk)
"Hocam toplantıda *'GitHub'a entegre edebilir miyiz?'* diye sormuştuk. Biz de ana proje deposundan ayrı, içinde hiç rapor/slayt olmayan tertemiz bir **`enesgadis/gadagent-demo`** deposu oluşturduk. İçinde 6 ayrı senaryo klasörü var ve her klasörde o hatayı anlatan **`HATA_ACIKLAMASI.md`** dosyası bulunuyor."

*[Şimdi `GADAgentGate.exe` penceresine geç.]*
1. *[Üst çubukta **`enesgadis/gadagent-demo`** yazıp **`GitHub Çek`** butonuna bas — "Bakın dallar ve açılır/kapanır klasör ağacı GitHub'dan doğrudan indi."]*
2. *[Sol ağaçta **`01_ayse_mehmet_yetki_acigi` → `HATA_ACIKLAMASI.md`** aç — "Her klasörde senaryonun açıklaması var."]*
3. *[Sağdan **`cand-s1/mehmet-delete-customer`** seç → **`Tara`** — "Birleşik yetki açığı yakalandı, turuncu Tech Lead onayı ve TRIZ #2 çözümü geldi; alt sekmede hem birincil GitHub hem yeşil EPO OPS patent rozeti görünüyor."]*
4. *[Hemen ardından **`cand-s2/mehmet-delete-customer`** seç → **`Tara`** — "TRIZ #2 ile `is_admin` ayrılınca aynı PR artık yeşil onay alıyor."]*
5. *[Son olarak **`cand-s4/invoice-fmt`** seç → **`Tara`** — "Aynı dosyada farklı fonksiyonlarda oldukları için TRIZ #1 ile gereksiz kilit açılıyor."]*

*[Slayta geri dön.]*
"Ayrıca `.github/workflows/gadagent-gate.yml` iş akışıyla gerçek bir GitHub Pull Request açıldığında da aynı kapı otomatik çalışıp yorum yazabiliyor ve açık varsa `exit 2` ile Merge'ü durdurabiliyor."

---

## Slayt 7 — 40 Koşuluk System 1 Eval: Öncesi vs. Sonrası · `7 / 10` (1.5 dk)
"Üretken `gemini-3.5-flash-lite` ile gerçek karar modeli **`gemini-decision-1`** arasındaki farkı aynı 10 senaryo × 4 kırılma varyantında (toplam 40 koşu) ölçtük:
- **Bileşik skor:** `0.6617`'den **`0.9614 / 1.0000`**'e çıktı.
- **Option-Order Bias:** Üretken modelde 8 senaryonun 7'sinde seçenek sırası değişince karar kayıyordu (`0.8750`); `gemini-decision-1` ile **sıfır sapma (`0.0000`, 0 ihlal)** aldık.
- **Kalibrasyon hatası (ECE):** `0.3450`'den **`0.0496`'ya** düştü.
- **Rejection Correctness:** **`1.0000`** — kapsam dışı veya belirsiz her şeyi doğru reddetti.
- **Medyan gecikme:** `1278 ms`'den **`492.1 ms`'ye** indi ve **`output_tokens: 0`** ile çalıştı."

---

## Slayt 8 — 16 PR Çifti × 3 Yöntem (Ön Bulgu) & Hata Günlüğü · `8 / 10` (1 dk)
"Araştırma sorumuz için 8 yetki açığı ve 8 güvenli kontrolden oluşan 16 PR çiftini üç yöntemle denedik. Veri seti 16 kontrollü çift olduğu için bunu **ön bulgu** olarak sunuyoruz:
- Klasik AST ve Tekil PR incelemesi 8 açığın tamamını kaçırdı (**%0 Recall**).
- **GADAgent-Gate** ise **8/8 (%100 Recall)** yakaladı ve güvenli çiftlerde **%0.0 yanlış alarm (`FPR ≤ %10` hedefi sağlandı, F1 = 1.0000)** verdi.

Şeffaf hata günlüğümüzde üç önemli nokta var:
1. İlk `gemini-decision-1` denememizde `score` cevabı da `probabilities` içerdiği için ayrıştırıcımız onu `choice` sanıp şiddeti sabit `5.0` yapıyordu (`%37.5` yanlış alarm). JSONL loglarından yakalayıp düzeltince FPR `%0.0` oldu.
2. TRIZ matrisinde `185 / 1521` hücre dolu; boş hücrelere uydurma ilke eklemiyoruz, dürüstçe 'boş hücre' diyoruz.
3. Derin davranışsal AST şu an Python (`.py`) kapsamındadır ve en az 2 eşzamanlı dal/PR gerektirir."

---

## Slayt 9 — Test ve Doğrulama Aşamaları · `9 / 10` (45 sn)
"Tüm sonuçlarımız 6 ayrı uçtan uca testle tekrar üretilebilir durumdadır:
1. `eval_faz2.py` → 40 JSON log, **`0.9614`** skor.
2. `eval_final_pr_pairs.py` → 16 PR çifti, **`%100 Recall / %0.0 FPR`**.
3. `demo_ayse_mehmet.py` → Canlı exploit ve TRIZ #2 blok doğrulaması.
4. `enesgadis/gadagent-demo` → **`GitHub Çek`** ile **6/6** senaryo doğru karar.
5. `gadagent.py github-gate` → Senaryo 01'de **`exit 2` (blok)**, Senaryo 02'de **`exit 0` (temiz)**.
6. `EPO OPS 3.2` canlı patent kontrolü ve `build_exe.ps1` → **`0 .env` sızıntısı**."

---

## Slayt 10 — Sonuç ve Kaynakça · `10 / 10` (30 sn)
"Özetle: Çoklu ajan çağında tekil PR incelemesi birleşik yetki açıklarını kaçırıyor. Biz `gemini-decision-1` (`output_tokens: 0`, ~492 ms), davranışsal AST, Yazılım TRIZ (#2), canlı GitHub/SO + EPO OPS kaynakları ve Tech Lead/GitHub Actions kapısıyla bu açığı birleştirme öncesinde yakalıyoruz. Tüm akademik ve teknik kaynaklarımız bu slaytta yer alıyor. Dinlediğiniz için teşekkür ederim, sorularınızı alabilirim."

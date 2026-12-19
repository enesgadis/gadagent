# YZM-A615 — FİNAL SUNUM & CANLI DEMO OKUMA METNİ (21 Aralık 2026)

> **Not:** Telefondan doğrudan okuyabilirsin. Slaytlarda konuşma metni yoktur; sadece temiz başlıklar, tablolar ve ekran görüntüleri vardır. Toplam süre: **~10 dakika** (Slaytlar 6 dk + Canlı Demo 4 dk).

---

## Slayt 1 — Kapak
> "Merhaba hocam, ben Enes Gadiş. Kırmızı Hap yolunda geliştirdiğim **GADAgent-Gate** projesinin Final sunumunu yapıyorum. Perşembe günkü toplantımızda netleştirdiğimiz gibi projeyi daraltıp çok somut bir soruna odakladık: **Tek başına güvenli olan, ancak birleştiğinde yetki açığı doğuran çoklu-ajan PR çiftlerini merge öncesi yakalayan bir karar ve TRIZ kapısı.**"

## Slayt 2 — Temel Sorun & Rakip Analizi ("Ortak Patron Eksikliği")
> "Aynı repoda birden fazla kişi farklı ajanlarla — örneğin Ayşe Claude Code ile, Mehmet Cursor ile — paralel PR açtığında **ortak bir patron eksikliği** oluşuyor.
>
> Mevcut araçlara baktığımızda **Claude Code Review** ve **Cursor Bugbot** her PR'ı kendi diff'i içinde tekil inceliyor; **Merget** ise daha çok parametre/imza uyumsuzluğuna bakıyor. Bizim kapımız ise kendini **sahip düzeyinde bir PR reviewer** olarak konumlandırıyor: sorunu işaretliyor, incelenecek satırları ve çözümü öneriyor, son kararı Tech Lead'e bırakıyor."

## Slayt 3 — Araştırma Sorusu (RQ) ve Hipotezler
> "Çalışmamızın araştırma sorusu şu: *Tek başına güvenli ama birleşince yetki açığı doğuran ajan PR çiftlerini, davranışsal kod analizi ile karar modelini birleştiren bir merge öncesi kapı, yalnızca AST imza kontrolü ve tekil PR incelemesine göre ne kadar iyi yakalar?*
>
> Hipotezimiz ($H_1$), birleşik kapının tespit oranını anlamlı biçimde artırırken **yanlış pozitif oranını yüzde 10 tavanının altında** tutmasıdır."

## Slayt 4 — Uç Örnek: Ayşe (PR A) ve Mehmet (PR B)
> "Hocam sizinle birlikte seçtiğimiz uç vaka tam olarak bu:
> - Başlangıç kodunda `require_admin` fonksiyonu yönetici olmayan kullanıcıda **hata fırlatarak** işlemi durduruyor.
> - **PR A'da Ayşe'nin ajanı** kodu sadeleştirip `require_admin` fonksiyonunu `True/False` dönecek şekilde değiştiriyor ve mevcut bütün eski çağrıları da güncelliyor.
> - **PR B'de Mehmet'in ajanı** ise aynı gün eski koda bakarak yeni bir `delete_customer` uç noktası ekliyor ve `require_admin`'in hâlâ hata fırlatıp durduracağını sanarak dönüş değerini kontrol etmiyor.
> - İkisi birleştiğinde `require_admin` sessizce `False` dönüyor, kod alt satıra geçiyor ve **giriş yapmış sıradan bir kullanıcı istediği müşteriyi silebiliyor.**"

## Slayt 5 — Neden Gözden Kaçar? (5 Kontrolün Hepsi Geçer)
> "Bu açığın tehlikesi şu: 5 klasik kontrolün tamamından geçiyor.
> 1. PR A tek başına testlerini geçiyor.
> 2. PR B tek başına `main` üzerinde testlerini geçiyor.
> 3. Git farklı dosyalar olduğu için sıfır çakışma diyor.
> 4. Klasik AST parametre kontrolü, fonksiyon adı ve parametre sayısı (`require_admin(user)`) aynı kaldığı için sıfır uyarı veriyor.
> 5. 'Yönetici silebiliyor mu?' testi bile geçiyor.
> Açığı ancak birleşmiş kodda yetkisiz kullanıcı testi yapılırsa ya da bizim kapımız gibi merge öncesi birleşik davranış analizi yapılırsa yakalayabiliyoruz."

## Slayt 6 — GADAgent-Gate'in 5 Adımı & TRIZ #2 Çözümü
> "Bizim kapımız bu birleşmeyi 5 adımda yakalıyor:
> 1. **Davranışsal Kod Analizi:** PR A'nın `require_admin` fonksiyonunu `raise`'den `return bool`'a çevirdiğini, PR B'nin ise bunu `customers.py` 6. satırda dönüş değerini kontrol etmeden çağırdığını buluyor.
> 2. **Karar Modeli (System 1):** 'Bu iki değişiklik birleşince yetki kontrolü etkisiz kalıyor mu?' riskini ölçüyor.
> 3. **Eşik:** Risk eşiği aşıldığı için birleşmeyi durduruyor (`HITL_TECH_LEAD_REQUIRED`).
> 4. **Yazılım TRIZ (#2 Ayırma / Taking out):** Çelişkiyi çözmek için somut mimari öneri veriyor: *`require_admin` hata fırlatmaya devam etsin; `True/False` dönen yeni fonksiyonun adı `is_admin` olsun.*
> 5. **Tech Lead Onayı:** Tech Lead onaylıyor ve kopyalanabilir görev PR A'nın ajanına geri gidiyor."

## Slayt 7 — 16 PR Çifti × 3 Yöntem Kıyaslama Deneyi Sonuçları
> "Hipotezimizi ölçmek için 8'i birleşik yetki açığı doğuran, 8'i tamamen güvenli **16 gerçekçi PR çifti** hazırlayıp 3 yöntemle koşturduk:
> - **Yalnızca Klasik AST İmza Kontrolü:** 8 açıktan **0'ını** yakaladı (`Recall = %0`).
> - **Tekil PR İncelemesi:** Her PR tek başına güvenli olduğu için 8 açıktan **0'ını** yakaladı (`Recall = %0`).
> - **GADAgent-Gate Birleşik Kapısı:** 8 yetki açığının **8'ini de (`Recall = %100`)** yakaladı ve 8 güvenli çiftte **%0 yanlış pozitif** üreterek `%10` tavanının altında kaldı.
>
> Dürüst bir not: Güvenli 5 auth çiftinde davranışsal analiz sıfır alarm üretse de ücretsiz Gemini ihtiyatlı olarak 'belirsiz' döndürdü; bu da kalibre Jev karar modelinin önemini bir kez daha gösteriyor."

## Slayt 8 — Yazılım TRIZ + Canlı Kaynaklar (EPO OPS, GitHub Issues, Stack Overflow)
> "Toplantıdaki geri bildirimleriniz doğrultusunda iki önemli iyileştirme yaptık:
> - **TRIZ Matrisi:** Mekanik terimlerin tamamını kaldırdık; 39 parametreyi **Mann & Dewulf (2005)**, **Rea (2001/2002)** ve **ISO/IEC 25010** yazılım/güvenlik modeline bağladık.
> - **Canlı Kaynaklar:** Sabit patent listesini tamamen sildik. Onaylanan **EPO OPS (Espacenet)** anahtarıyla Microsoft'un 10 Aralık 2026 tarihli `US20260397608A1` patentini canlı çektik; ayrıca yazılım dikeyine özel canlı **GitHub Issues** (`microsoft/TypeScript#13219` throws/catch sözleşmesi) ve **Stack Overflow** aramalarını ekledik."

## Slayt 9 — 40 Koşuluk System 1 Eval & Şeffaf Sınırlar
> "System 1 tarafında 40 canlı koşuda toplam **0.6617** skor ölçtük (`Injection = 1.0`, `Stale = 10/10`, `OrderBias = 0.875`). Sözleşmemiz `typesafe/jev-1.14` için hazır; ücretsiz Gemini'nin 1.3 sn gecikmesi ve sıra yanlılığı, genel LLM'in neden gerçek bir System 1 karar modeli yerine geçemediğinin kanıtı oldu.
>
> Bilinen sınırlarımız da şeffaf: Davranışsal AST şu an Python ve commit edilmiş Git dalları içindir; gerçek GitHub entegrasyonu yerine yerel IDE ve sıfır `.env` sızıntılı Windows EXE üzerinden simüle edilmiştir."

## Slayt 10 — Canlı Demo Akışı (3 Adım — Şimdi Ekranda Gösteriyorum)
> "Şimdi son olarak 3 adımlı canlı demomuzu göstereyim:
> 1. Önce terminalde `python faz2/demo_ayse_mehmet.py` ile **PR A ve PR B'nin ayrı ayrı testleri geçtiğini**,
> 2. Ardından ikisi birleştiğinde **sıradan bir kullanıcının `cust-42` müşterisini gerçekten sildiğini**,
> 3. Son olarak da **GADAgent-Gate IDE panelinde** aynı birleşmenin `app/customers.py:6` satırında nasıl yakalanıp durdurulduğunu ve TRIZ #2 `is_admin` önerisinin nasıl çıktığını gösteriyorum. Dinlediğiniz için teşekkür ederim."

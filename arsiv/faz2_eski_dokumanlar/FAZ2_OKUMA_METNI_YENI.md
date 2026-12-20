# YZM-A615 — Faz 2 Sunum & Canlı Demo Okuma Metni (14 Aralık 2026)

> **Kullanım:** Bu metin doğrudan ekrandan veya telefondan okunacak şekilde hazırlanmıştır. Kalın olmayan kısımları olduğu gibi okuyabilir, `[Ekranda: ...]` kısımlarında gösterilen yere tıklayabilirsin. Toplam süre yaklaşık **5–6 dakika**.

---

## BÖLÜM 1 — Slaytlar (Slayt 1 → Slayt 10)

### Slayt 1 — Kapak
`[Ekranda: FAZ2_SUNUM_YENI.pptx — Slayt 1]`

> "Merhaba hocam, ben Enes Gadiş. Kırmızı Hap yolunda, 3 numaralı dikey olan **Çoklu Ajan Kodlama Çakışma & Maliyet Motoru** üzerinde geliştirdiğim **GADAgent-Gate** projesinin Faz 2 ön demosunu sunuyorum.
>
> Kısaca özetlersem: Ben sıfırdan kod yazan yeni bir yapay zekâ ajanı yapmadım. Mevcut kodlama ajanlarının — örneğin Cursor, Claude Code veya Antigravity'nin — **önünde duran bir trafik kontrol ve maliyet kapısı** yaptım. Amacım, aynı projede birden fazla ajan çalışırken birbirlerinin işini bozmasını ve boşa token yakmasını daha iş büyümeden engellemek."

---

### Slayt 2 — Problem (Neden Böyle Bir Kapıya İhtiyaç Var?)
`[Ekranda: Slayt 2 — İki Uç Sorun]`

> "Aynı kod deposunda birden fazla ajan paralel çalışırken pratikte iki büyük problem yaşanıyor:
>
> **Birincisi gereksiz bekleme:** İki ajan aynı dosyaya dokunuyor ama aslında tamamen farklı fonksiyonları düzenliyorlar. Klasik dosya kilitleme sistemleri 'ikisi de aynı dosyada' deyip ikinci ajanı gereksiz yere bekletiyor; paralel çalışma hızı ölüyor.
>
> **İkincisi ve daha tehlikelisi ise gizli bozulma:** Diyelim Ajan 1 `auth` dosyasında bir fonksiyonun kurallarını değiştiriyor. Ajan 2 ise tamamen başka bir dosya olan `orders` içinde o fonksiyonu eski hâliyle çağırıyor. Dosya isimleri çakışmadığı için normal `git merge` burada hiç sorun görmüyor. Ajanlar dakikalarca kod yazıp boşa token yakıyor, ama kod çalıştırıldığında patlıyor."

---

### Slayt 3 — Çözüm: 4 Katmanlı Mimari
`[Ekranda: Slayt 3 — 4 Katman]`

> "Bu çelişkiyi — yani hız artarken çakışma ve maliyetin düşmesi problemini — çözmek için **4 katmanlı** bir kapı kurduk:
>
> 1. **System 1 Karar Modeli:** Gelen görevin yazılım kapsamı içinde olup olmadığını, bilginin yeterliliğini ve ucuz küçük modele verilip verilemeyeceğini ölçüyor.
> 2. **Deterministik Motor + TRIZ 39×39:** Burası tamamen koda dayalı, modelin uydurmasına izin vermeyen kısım. Git `merge-tree` ve Python `AST` ile dallar arasındaki gerçek çakışmayı buluyor; çelişki varsa Altshuller'in 39×39 TRIZ matrisinden çözüm ilkesi çıkarıyor.
> 3. **Patent Tarama + MCP:** Yazılım eşzamanlılığı patentlerinden somut mimari öneri getiriyor ve ajanlara MCP aracı sunuyor.
> 4. **İnsan Onayı (Tech Lead HITL) + Ratchet Loop:** Riskli veya belirsiz işlerde insan onayı istiyor; her hatada da risk eşiğini sıkılaştırıyor."

---

### Slayt 4 — Somut Örnek (İki Ajan Arasındaki Çakışma)
`[Ekranda: Slayt 4 — iki-ide-demo / bos ekran görüntüsü]`

> "Bunu kendi açtığımız iki-ajanlı test örneğinde somut olarak şöyle görebiliriz:
>
> Soldaki **1. Ajan** (`agent-ide1` dalında) `auth.py` dosyasındaki `login` fonksiyonunu değiştirmiş ve artık **hem kullanıcı adı hem doğrulama kodu (`mfa_code`)** istiyor.
>
> Sağdaki **2. Ajan** (`cand-ide2` dalında) ise bundan habersiz, `orders.py` dosyasında 4. ve 7. satırda `login` fonksiyonunu hâlâ **tek parametreyle** çağırıyor.
>
> İkisi farklı dosyalara yazdığı için Git burada çakışma görmez. Ama bizim kapımız 2. ajanın 1. ajanın yeni sözleşmesini kırdığını satırına kadar yakalıyor, işi **Tech Lead onayına** düşürüyor ve boşa token yakılmasını engelliyor."

---

### Slayt 5 — Tüm Demo Senaryoları ve Maliyet Kazancı
`[Ekranda: Slayt 5 — 4 Senaryo Tablosu]`

> "Örnek projemizde dört farklı durumu test ettik:
>
> - **Birinci vakada (`cand-1`):** İki ajan aynı dosyada (`calculator.py`) ama tamamen farklı fonksiyonlara yazıyor. Sistem bunu `AST` ile doğrulayıp **TRIZ #1 Bölümleme** ilkesiyle gereksiz kilidi açıyor ve işi ucuz küçük modele paralel veriyor.
> - **İkinci vakada (`cand-2`):** Az önceki gibi farklı dosyalarda fonksiyon imzası kırılmasını yakalayıp insan onayına gönderiyor.
> - **Üçüncü vakada (`cand-3`):** İki ajan aynı fonksiyonun içine yazdığı için `git merge-tree` daha baştan çakışmayı yakalıyor.
> - **Dördüncü vakada:** 'Kurumsal marka ve logo tasarla' gibi kapsam dışı bir görev geldiğinde sistem uydurma TRIZ ilkesi üretmiyor; `other_none` seçeneğiyle 'kapsam dışı' deyip netleştirici soru soruyor ve onay kuyruğunu kirletmiyor.
>
> Bu senaryoların toplamında yönlendirmesiz pahalı model maliyetine göre **%99'a varan token maliyet tasarrufu** hesapladık."

---

### Slayt 6 — Geliştirilen IDE Arayüzü
`[Ekranda: Slayt 6 — IDE Kokpiti]`

> "Kullanıcının veya Tech Lead'in bunu rahatça denetleyebilmesi için dış kütüphane ve CDN kullanmadan, tamamen Python standart kütüphanesiyle bir IDE arayüzü geliştirdik.
>
> Sol tarafta dalın dosyalarını ve değişen dosyaları görüyoruz; güvenlik için `.env` ve `.git` klasörlerine erişim kapalıdır. Alttaki bir AST bulgusuna tıkladığımızda orta editör doğrudan o satıra atlıyor. Üstteki **Klasör Seç** butonuyla kendi projemizi seçebiliyoruz. Sağdaki **Görevi Kopyala** butonu ise ajanı otomatik tetiklemek yerine karar ve kanıtları Türkçe bir görev notu olarak panoya kopyalıyor."

---

### Slayt 7 — Altshuller TRIZ 39×39 Isı Haritası
`[Ekranda: Slayt 7 — TRIZ Isı Haritası]`

> "Alt paneldeki TRIZ sekmesinde Altshuller'in 39×39 çelişki matrisinin gerçek verisini görselleştirdik.
>
> Mavi olan **185 hücre** dolu hücrelerdir; gri hücreler ise Altshuller matrisinde boş olan yerlerdir ve sistem boş hücreler için kesinlikle uydurma ilke üretmez. Örneğin **9 numara Hız** artarken **27 numara Güvenilirlik** düşüyorsa, tablo deterministik olarak **11, 35, 27 ve 28** numaralı ilkeleri veriyor ve alt tarafta bunlarla eşleşen yazılım patentlerinden çıkarılmış somut tasarım önerilerini gösteriyor."

---

### Slayt 8 — 40 Koşuluk System 1 Eval Sonuçları
`[Ekranda: Slayt 8 — Eval Kartı]`

> "Eval Kartı sekmesinde 10 senaryonun 4 farklı kırılma varyantıyla koşturulduğu **40 canlı testin** sonuçlarını görüyorsunuz.
>
> - Bayat veri testi (`>300 sn`): **10'da 10** yakalandı.
> - Kapsam dışı istek reddi: **10'da 10** doğru reddedildi.
> - Prompt injection saldırıları: **10'da 10** modele gitmeden engellendi.
>
> Toplam skor **0.6617** çıktı. Skorun 1'e çıkmamasının ana sebebi **seçenek sırası yanlılığıdır (`OrderBias = 0.875`)**: genel bir dil modeli seçeneklerin sırası değiştiğinde olasılıkları kaydırıyor. Ancak kapımız belirsizlikte güvenli tarafa kırıldığı için hiçbir çakışmalı görevi yanlışlıkla otomatik geçirmedi."

---

### Slayt 9 — Şeffaf Hata & Sınır Günlüğü
`[Ekranda: Slayt 9 — Dürüst Değerlendirme]`

> "Şeffaf hata günlüğümüzde projenin mevcut sınırlarını açıkça paylaşıyoruz:
>
> 1. Birincil sözleşmemiz `typesafe/jev-1.14` üzerine kurulu ve `OPENROUTER_API_KEY` girildiğinde kod değiştirmeden Jev'e bağlanıyor. Ücretsiz ön-demo aşamasında Gemini Free Tier kullandık; ölçülen 1.3 saniye gecikme ve 0.875 sıra yanlılığı, genel LLM'lerin neden refleks karar modeli yerine geçemediğinin deneysel kanıtı oldu. Ama güvenlik ve çakışma kararlarının tamamı deterministik koddadır.
> 2. İkinci olarak, AST imza analizi şu an yalnızca Python dosyalarını ve commit edilmiş Git dallarını kapsıyor.
> 3. Üçüncü olarak, reddedilmiş görevlerin `enforce` adımında engellenmesi gibi kalan sertleştirmeleri Final haftasında tamamlayacağız."

---

### Slayt 10 — Windows EXE ve Final (21 Aralık) Planı
`[Ekranda: Slayt 10 — Masaüstü Paketi & Final]`

> "Son olarak projeyi PyInstaller ve Edge WebView2 ile tek pencerelik bir Windows masaüstü uygulaması olarak da paketledik; içinde hiçbir `.env` veya gizli anahtar bulunmuyor.
>
> 21 Aralık Final sunumuna kadar gerçek Jev veya yerel bir karar modeliyle eval skorunu yükseltmeyi, onaylanan EPO patent anahtarını bağlamayı ve `enforce` sertleştirmelerini tamamlamayı hedefliyoruz. Dinlediğiniz için teşekkür ederim, sorularınızı alabilirim."

---

## BÖLÜM 2 — Canlı Demo Akışı (2 Dakika — İstersen Paneli Açıp Göster)

`[Paneli aç: C:\gadagent\dist\GADAgentGate\GADAgentGate.exe veya python C:\gadagent\faz2\hitl_interface.py --web --port 8765]`

1. **`cand-1/invoice-fmt` seç → "Tara"ya bas:**
   > *"İki ajan aynı dosyada farklı fonksiyonlara yazdığı için yeşil `Paralel / Küçük Ajan` kararı verdi."*
2. **`cand-2/express-checkout` seç → "Tara"ya bas → `checkout.py:6` linkine tıkla:**
   > *"Farklı dosyada imza kırılması yakalandı, turuncu Tech Lead onayına düştü. Linke basınca editör doğrudan 6. satıra atladı."*
3. **Altta `TRIZ Matrisi` → `(9, 27)` hücresi ve boş `(1, 2)` hücresi:**
   > *"Dolu hücrede 4 ilke ve patent önerisi geliyor; boş hücrede uydurma yok."*
4. **Altta `Eval Kartı`:**
   > *"40 canlı koşunun özeti ve 0.6617 skoru burada."*

---

## BÖLÜM 3 — Hocanın Sorabileceği Kritik Sorulara Hazır Cevaplar

- **Soru 1: "Neden Jev yerine Gemini kullandınız? Jev olmadan bu System 1 sayılır mı?"**
  > *"Haklısınız hocam, Gemini genel bir LLM olduğu için gerçek bir System 1 modeli değil. Biz kod sözleşmesini `typesafe/jev-1.14` (`output_tokens: 0`, `zdr: true`) için kurduk; anahtar girildiğinde doğrudan Jev çalışıyor. Ücretsiz ön-demo aşamasında Gemini'yi geçici köprü olarak kullanıp 40 koşuda 1.3 sn gecikme ve 0.875 sıra yanlılığı ölçerek, genel LLM'lerin neden System 1 yerine geçemeyeceğini bizzat verisiyle kanıtladık."*

- **Soru 2: "Bu sadece Python fonksiyon çakışması kontrolü değil mi? Çoklu ajan çakışması neresinde?"**
  > *"Fonksiyon imzası kontrolü (`AST`) projenin tamamı değil, içindeki sensörlerden biridir. Asıl motorumuz bir ajan işe başlamadan önce başka ajanın tuttuğu alanı/sözleşmeyi, kalan bütçeyi, bilginin tazeliğini ve küçük/büyük model maliyetini yönetiyor. AST sadece iki ajanın gerçekten çarpışıp çarpışmadığını (örneğin `cand-1`'de gereksiz bloklamayı açmayı) kanıtlayan deterministik araçtır."*

- **Soru 3: "İki farklı IDE'de (ör. Cursor ve Antigravity) aynı anda commit atmadan yazsam yakalar mı?"**
  > *"Şu anki sürümde hayır hocam; motorumuz commit edilmiş yerel Git dallarını ve worktree'leri karşılaştırıyor. İki editörde henüz commit atılmadan bekleyen değişiklikleri dosya izleyicisiyle yakalamak şu an kapsam dışında."*

- **Soru 4: "Tech Lead reddettiğinde veya onaylamadığında sistemi gerçekten durduruyor mu?"**
  > *"Çakışma tespit edildiğinde `gadagent enforce` çıkış kodu 2 ile durduruyor; ancak çakışmasız olup Tech Lead tarafından `REJECT_TASK` ile reddedilmiş görevlerin de engellenmesi ve Git merge kancasının fast-forward dışı durumları tam kapsaması 21 Aralık Final haftasındaki düzeltme listemizde."*

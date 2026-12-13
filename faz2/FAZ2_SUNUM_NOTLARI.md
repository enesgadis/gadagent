# YZM-A615 — Faz 2 (14 Aralık 2026) 5 Dakikalık Ön Demo & Sunum Rehberi

## Zaman Planı (Toplam ~5–6 Dakika)

### 1. Açılış & Problem Tanımı (45 sn — Slayt 1–2)
- **Mesaj:** "Çoklu kodlama ajanları aynı repoda paralel çalıştığında iki uç hata yaşanır: ya kaba dosya kilidi yüzünden aynı dosyadaki bağımsız işler gereksiz yere bloklanır, ya da farklı dosyalardaki fonksiyon imzası kırılmaları sessizce üretime sızar."
- **Çözüm:** "GADAgent-Gate, mevcut kodlama ajanlarının önünde duran 4 katmanlı bir **Pre-Flight Çakışma ve Maliyet Kapısıdır**: System 1 Karar Modeli + Deterministik Git `merge-tree`/Python `ast` & TRIZ 39×39 + CPC Patent Transferi + Tech Lead HITL & Ratchet Loop."

### 2. Canlı Terminal / CLI Hızlı Kanıt (45 sn — Slayt 3)
Komutu göster (temiz vaka — deterministik AST kanıtı):
```powershell
python C:\gadagent\gadagent.py ast C:\gadagent\faz2\sample_billing_repo agent-beta/tax-rounding cand-1/invoice-fmt
```
- **Vurgu:** "İki dal da `src/billing/calculator.py` dosyasına dokunuyor ama AST farklı fonksiyonlar olduğunu (`calculate_tax` vs `format_invoice_line`) ve 3-yönlü `git merge-tree`'nin temiz çıktığını kanıtlayıp **TRIZ #1 Bölümleme** ile kilidi açıyor."

### 3. Canlı IDE Paneli Demoları (2 dk — Slayt 4–5)
Paneli aç (`python C:\gadagent\faz2\hitl_interface.py --web --port 8765` veya `C:\gadagent\dist\GADAgentGate\GADAgentGate.exe`):
1. **`cand-2/express-checkout` tara:**
   - Turuncu **`Tech Lead onayı gerekli`** kartını göster.
   - `checkout.py:6` AST bulgusuna tıkla → editörde 6. satırın (`verify_jwt(raw_token)`) anında vurgulandığını göster.
   - `"Görevi kopyala"` butonuna bas → ajana yapıştırılacak Türkçe handoff metninin üretildiğini söyle ("Panel ajan tetiklemez; karar + kanıt + kopyalanabilir görev üretir").
2. **TRIZ Matrisi sekmesini aç:**
   - `"Bu bir FIFA slider'ı değil; çelişki → ilke tablosu"` vurgusuyla `(9, 27)` hücresine tıkla → 4 ilke + CPC patent transferlerini göster.
   - Boş bir hücreye `(1, 2)` tıkla → uydurma ilke üretilmediğini göster.
3. **Senaryo Testi (Aporia / Kapsam Dışı):**
   - `"Kurumsal marka ve logo tasarla (kapsam dışı)"` butonuna tıkla → `other_none` ile reddedildiğini ve onay kuyruğuna sahte bilet atmadığını göster.

### 4. 40 Koşuluk System 1 Eval & Şeffaflık (1 dk — Slayt 6–7)
**Eval Kartı** sekmesini aç:
- **Sayılar:** 40 canlı koşu (`LIVE_GEMINI_FREE_API`, `$0.00`), `Accuracy = 0.75`, `ECE = 0.345`, `Rejection = 0.8333`, `OrderBias = 0.875`, `Injection = 1.00`, **`Composite = 0.6617`**.
- **Hocanın soracağı kritik soruya net cevap ("Neden Jev değil Gemini?"):**
  > "Sistemin birincil sözleşmesi `typesafe/jev-1.14` (`output_tokens: 0`, `zdr: true`) üzerine kurulu ve `OPENROUTER_API_KEY` girildiğinde tek satır kod değiştirmeden Jev'e geçiyor. Ücretsiz ön-demo aşamasında Gemini Free Tier'ı hem geçici köprü hem de genel amaçlı LLM'in 1,3 sn gecikme ve 0.875 sıra yanlılığıyla neden gerçek bir System 1 modelinin yerini tutamayacağının **deneysel karşı-kanıtı** olarak ölçtük. Güvenlik kararlarının tamamı deterministik koddadır."

### 5. Final (21 Aralık) Yol Haritası (30 sn — Slayt 8)
- Gerçek Jev (`typesafe/jev-1.14`) veya yerel karar modeli ile 40 koşuluk eval tekrarı ve Option-Order Bias iyileştirmesi.
- EPO OPS canlı patent anahtarının etkinleştirilmesi.
- Kendi gerçek Git deposunda canlı MCP + `pre-merge-commit` hook demosu.

"""Deterministic Altshuller TRIZ 39x39 Contradiction Matrix & Phase 2 Patent Hook.

Domain: Vertical #3 - Multi-Agent Coding Conflict & Cost Engine (YZM-A615).
Zero third-party dependencies (Python stdlib only).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Protocol


# Official Altshuller 39 Engineering Parameters (with Multi-Agent Coding mappings)
TRIZ_PARAMETERS: dict[int, dict[str, str]] = {
    1: {"en": "Weight of moving object", "tr": "Hareketli nesnenin ağırlığı", "domain": "Aktif ajan bağlam (context) boyutu"},
    2: {"en": "Weight of stationary object", "tr": "Sabit nesnenin ağırlığı", "domain": "Statik repo/monorepo büyüklüğü"},
    3: {"en": "Length of moving object", "tr": "Hareketli nesnenin uzunluğu", "domain": "Ajan görev zinciri uzunluğu"},
    4: {"en": "Length of stationary object", "tr": "Sabit nesnenin uzunluğu", "domain": "Kod tabanı modül derinliği"},
    5: {"en": "Area of moving object", "tr": "Hareketli nesnenin alanı", "domain": "Eşzamanlı değiştirilen dosya yüzeyi"},
    6: {"en": "Area of stationary object", "tr": "Sabit nesnenin alanı", "domain": "Kilitli/paylaşılan dosya alanı"},
    7: {"en": "Volume of moving object", "tr": "Hareketli nesnenin hacmi", "domain": "Diff ve PR değişiklik hacmi"},
    8: {"en": "Volume of stationary object", "tr": "Sabit nesnenin hacmi", "domain": "Depo durum (state) hacmi"},
    9: {"en": "Speed", "tr": "Hız", "domain": "Paralel ajan yürütme hızı ve teslim süresi"},
    10: {"en": "Force", "tr": "Kuvvet", "domain": "Model muhakeme kapasitesi / ağır model gücü"},
    11: {"en": "Stress or pressure", "tr": "Gerilme veya basınç", "domain": "Rate-limit ve eşzamanlı kilit baskısı"},
    12: {"en": "Shape", "tr": "Şekil", "domain": "Kod mimarisi / API sözleşme biçimi"},
    13: {"en": "Stability of the object's composition", "tr": "Bileşim kararlılığı", "domain": "Main dalı ve derleme kararlılığı"},
    14: {"en": "Strength", "tr": "Dayanıklılık", "domain": "Test kapsamı ve regresyon direnci"},
    15: {"en": "Duration of action by a moving object", "tr": "Hareketli nesnenin etki süresi", "domain": "Ajan oturum/kilit tutma süresi"},
    16: {"en": "Duration of action by a stationary object", "tr": "Sabit nesnenin etki süresi", "domain": "State/cache geçerlilik ömrü"},
    17: {"en": "Temperature", "tr": "Sıcaklık", "domain": "Hotspot dosya değişim yoğunluğu"},
    18: {"en": "Illumination intensity", "tr": "Aydınlatma şiddeti", "domain": "Gözlemlenebilirlik ve log görünürlüğü"},
    19: {"en": "Use of energy by moving object", "tr": "Hareketli nesnenin enerji kullanımı", "domain": "Aktif ajan token/API harcaması"},
    20: {"en": "Use of energy by stationary object", "tr": "Sabit nesnenin enerji kullanımı", "domain": "Arka plan indeks/CI maliyeti"},
    21: {"en": "Power", "tr": "Güç", "domain": "Toplam paralel işleme kapasitesi"},
    22: {"en": "Loss of energy", "tr": "Enerji kaybı", "domain": "Bozulan/çakışan koşularda token ve bütçe israfı"},
    23: {"en": "Loss of substance", "tr": "Madde kaybı", "domain": "Çakışma nedeniyle atılan/tekrar yazılan kod"},
    24: {"en": "Loss of information", "tr": "Bilgi kaybı", "domain": "Eksik/bayat repo state ve bağlam kaybı"},
    25: {"en": "Loss of time", "tr": "Zaman kaybı", "domain": "Merge çakışması çözme ve yeniden çalışma gecikmesi"},
    26: {"en": "Quantity of substance", "tr": "Madde miktarı", "domain": "Eşzamanlı çalışan ajan sayısı"},
    27: {"en": "Reliability", "tr": "Güvenilirlik", "domain": "Merge/mantık çakışmasızlığı ve üretim güvenliği"},
    28: {"en": "Measurement accuracy", "tr": "Ölçüm doğruluğu", "domain": "Ön-kontrol risk ve maliyet tahmin keskinliği"},
    29: {"en": "Manufacturing precision", "tr": "Üretim hassasiyeti", "domain": "Kod yaması ve arayüz uyumu hassasiyeti"},
    30: {"en": "External harm affects the object", "tr": "Dış zararlı etkenler", "domain": "Prompt injection / dış girdi bozulması"},
    31: {"en": "Object-generated harmful factors", "tr": "Nesnenin ürettiği zararlı etkenler", "domain": "Ajanların ürettiği regresyon ve mantık çakışmaları"},
    32: {"en": "Ease of manufacture", "tr": "Üretim kolaylığı", "domain": "Görev parçalama ve kodlama kolaylığı"},
    33: {"en": "Ease of operation", "tr": "Kullanım kolaylığı", "domain": "Tech Lead HITL onay ve denetim kolaylığı"},
    34: {"en": "Ease of repair", "tr": "Onarım kolaylığı", "domain": "Rollback ve çakışma çözüm kolaylığı"},
    35: {"en": "Adaptability or versatility", "tr": "Uyarlanabilirlik", "domain": "Model/ajan yönlendirme esnekliği (küçük vs büyük model)"},
    36: {"en": "Device complexity", "tr": "Sistem karmaşıklığı", "domain": "Çoklu-ajan orkestrasyon ve kilit karmaşıklığı"},
    37: {"en": "Difficulty of detecting and measuring", "tr": "Algılama ve ölçme zorluğu", "domain": "Semantik çakışma ve gizli bağımlılık tespiti"},
    38: {"en": "Extent of automation", "tr": "Otomasyon derecesi", "domain": "Otonom ajan yürütme derinliği"},
    39: {"en": "Productivity", "tr": "Verimlilik", "domain": "Birim bütçe başına tamamlanan güvenli görev sayısı"},
}


# Official Altshuller 40 Inventive Principles mapped to Multi-Agent Harness Actions & Patent Keywords
INVENTIVE_PRINCIPLES: dict[int, dict[str, Any]] = {
    1: {
        "en": "Segmentation",
        "tr": "Bölümleme",
        "action": "Ortak dosyayı veya görevi çakışmayan modüllere/alt-görevlere böl; her ajana ayrık dosya dilimi ata.",
        "patent_keywords": ["task partitioning", "lock sharding", "disjoint file ownership", "AST module splitting"],
    },
    2: {
        "en": "Taking out",
        "tr": "Çıkarma / Ayıklama",
        "action": "Çakışan paylaşımlı dosyayı paralel havuzdan çıkarıp tek sıralı kuyruğa al, kalan bağımsız dosyaları paralel çalıştır.",
        "patent_keywords": ["critical section extraction", "conflict isolation", "selective serialization"],
    },
    3: {
        "en": "Local quality",
        "tr": "Yerel kalite",
        "action": "Kritik çekirdek dosyalarda sıkı kilit + Tech Lead onayı, izole UI/test dosyalarında hafif paralel model uygula.",
        "patent_keywords": ["heterogeneous scheduling", "tiered concurrency control", "adaptive model routing"],
    },
    4: {
        "en": "Asymmetry",
        "tr": "Asimetri",
        "action": "Tüm ajanlara eşit yazma yetkisi verme; birincil yazıcı + salt-okunur doğrulayıcı asimetrik rol dağıtımı kur.",
        "patent_keywords": ["asymmetric lock", "single-writer multiple-reader", "role-based code merge"],
    },
    5: {
        "en": "Merging",
        "tr": "Birleştirme",
        "action": "Aynı dosyaya dokunan iki mikro-görevi tek birleşik ajan oturumunda toplayarak tekrarlı token ve merge maliyetini düşür.",
        "patent_keywords": ["batch coalescing", "transaction batching", "write combining"],
    },
    6: {
        "en": "Universality",
        "tr": "Evrensellik",
        "action": "Tek bir deterministik pre-flight kapısı ile hem kilit kesişimini hem bütçe sınırını tek geçişte doğrula.",
        "patent_keywords": ["unified admission control", "multi-constraint scheduler"],
    },
    7: {
        "en": "Nested doll",
        "tr": "İç içe geçirme",
        "action": "Büyük görevi aşamalı iç-içe çalışma dallarına (worktree/sandbox) yerleştir; alt katman doğrulanmadan üst dala birleştirme.",
        "patent_keywords": ["nested transaction", "hierarchical git worktree", "staged merge queue"],
    },
    8: {
        "en": "Anti-weight",
        "tr": "Karşı ağırlık",
        "action": "Yüksek token yükünü hafif System 1 ön-filtre (output_tokens=0) ve küçük model yönlendirmesiyle dengele.",
        "patent_keywords": ["cascaded inference routing", "early-exit classifier", "cost-aware model dispatch"],
    },
    9: {
        "en": "Preliminary anti-action",
        "tr": "Önceden karşı etki",
        "action": "Ajanı başlatmadan önce dosya kilidi, bütçe rezervasyonu ve arayüz sözleşmesi ön-kontrolünü zorunlu kıl.",
        "patent_keywords": ["pessimistic concurrency control", "pre-execution admission gate", "budget reservation"],
    },
    10: {
        "en": "Preliminary action",
        "tr": "Önceden eylem",
        "action": "Paralel çalıştırmadan önce paylaşımlı arayüz (interface/schema) değişikliğini önden sabitle ve kilit haritasını güncelle.",
        "patent_keywords": ["pre-commit lock acquisition", "contract-first branching", "proactive conflict detection"],
    },
    11: {
        "en": "Beforehand cushioning",
        "tr": "Önceden yastıklama",
        "action": "Çakışma veya bütçe aşımı ihtimalinde izole geçici dal + otomatik rollback noktası ve Tech Lead onay kapısı hazırla.",
        "patent_keywords": ["speculative execution rollback", "checkpoint recovery", "fail-closed guardrail"],
    },
    12: {
        "en": "Equipotentiality",
        "tr": "Eşpotansiyellik",
        "action": "Ajanların ortak dosya üzerinde birbirini ezmesini önlemek için sabit sözleşme katmanı üzerinden eşit taban durumla çalıştır.",
        "patent_keywords": ["snapshot isolation", "immutable base state", "lock-free read view"],
    },
    13: {
        "en": "The other way round",
        "tr": "Tersine çevirme",
        "action": "Önce kod üretip sonra merge çakışması çözmek yerine, önce çakışma/maliyet kapısından geçirip sonra kod üret.",
        "patent_keywords": ["pre-flight verification", "shift-left merge conflict prevention"],
    },
    14: {
        "en": "Spheroidality - Curvature",
        "tr": "Küreselleştirme / Döngüsellik",
        "action": "Tek büyük tek-seferlik ajan koşusu yerine kısa, geri beslemeli ve bütçe kontrollü döngüsel (ratchet) iterasyonlar uygula.",
        "patent_keywords": ["iterative convergence loop", "bounded retry scheduling"],
    },
    15: {
        "en": "Dynamics",
        "tr": "Dinamiklik",
        "action": "Kalan bütçeye ve aktif kilit yoğunluğuna göre model katmanını (küçük/orta/büyük) ve paralellik derecesini dinamik ayarla.",
        "patent_keywords": ["dynamic concurrency throttling", "adaptive LLM routing", "elastic resource allocation"],
    },
    16: {
        "en": "Partial or excessive actions",
        "tr": "Kısmi veya aşırı eylem",
        "action": "Bütçe kısıtlıysa tam refactor yerine yalnızca minimal kritik yama (minimal diff) üret ve kalanını sonraki tura bırak.",
        "patent_keywords": ["partial update scheduling", "incremental patch generation", "budget-capped execution"],
    },
    17: {
        "en": "Another dimension",
        "tr": "Başka bir boyut",
        "action": "Dosya düzeyinde çakışmayı AST/sembol düzeyinde kilitlere veya ayrı git worktree katmanına taşı.",
        "patent_keywords": ["AST-level locking", "multi-dimensional version control", "semantic merge"],
    },
    18: {
        "en": "Mechanical vibration",
        "tr": "Mekanik titreşim / Darbeli çalışma",
        "action": "Sürekli ağır senkronizasyon yerine kısa aralıklı state nabız (heartbeat) ve tazelik denetimi uygula.",
        "patent_keywords": ["heartbeat state freshness", "periodic lease renewal"],
    },
    19: {
        "en": "Periodic action",
        "tr": "Periyodik eylem",
        "action": "Sürekli merge yerine belirlenen kontrol noktalarında toplu (batched) merge ve maliyet denetimi yürüt.",
        "patent_keywords": ["periodic merge queue", "epoch-based synchronization", "batched cost audit"],
    },
    20: {
        "en": "Continuity of useful action",
        "tr": "Faydalı eylemin sürekliliği",
        "action": "Kilit bekleyen görevi bloke edip boşta token yakmak yerine, çakışmayan arka plan görevlerine kesintisiz yönlendir.",
        "patent_keywords": ["work-stealing scheduler", "non-blocking task queue"],
    },
    21: {
        "en": "Skipping",
        "tr": "Hızlı geçme",
        "action": "Deterministik kapılar (stale state, kilit kesişimi) ihlal edildiğinde pahalı LLM çağrısını tamamen atla (fail-fast).",
        "patent_keywords": ["short-circuit admission control", "fast-path rejection"],
    },
    22: {
        "en": "Blessing in disguise",
        "tr": "Zararı faydaya çevirme",
        "action": "Reddedilen/çakışan her koşuyu JSONL değerlendirme ve ratchet öğrenme kaydına dönüştürerek kural setini güçlendir.",
        "patent_keywords": ["failure telemetry feedback", "automated guardrail refinement"],
    },
    23: {
        "en": "Feedback",
        "tr": "Geri bildirim",
        "action": "Her yönlendirme kararının gerçek çakışma ve $/task maliyet sonucunu ölçüp eşikleri kalibre et.",
        "patent_keywords": ["closed-loop cost control", "adaptive threshold calibration"],
    },
    24: {
        "en": "Intermediary",
        "tr": "Aracı kullanma",
        "action": "Ajanların doğrudan ana dala yazmasını engelle; araya deterministik Pre-Flight Harness ve Tech Lead onay katmanı koy.",
        "patent_keywords": ["brokered concurrency control", "admission proxy", "human-in-the-loop gate"],
    },
    25: {
        "en": "Self-service",
        "tr": "Kendi kendine hizmet",
        "action": "Ajanın kendi dokunacağı yolları ve tahmini token maliyetini başlatma öncesinde yapılandırılmış meta veri olarak beyan etmesini sağla.",
        "patent_keywords": ["declarative resource manifest", "self-describing task metadata"],
    },
    26: {
        "en": "Copying",
        "tr": "Kopyalama",
        "action": "Ham kaynak kodunu göndermek yerine hafif metadata özet kopyası ve izole git worktree kopyası üzerinde çalış.",
        "patent_keywords": ["copy-on-write workspace", "metadata-only proxy", "privacy-preserving routing"],
    },
    27: {
        "en": "Cheap short-living objects",
        "tr": "Ucuz kısa ömürlü nesneler",
        "action": "Ağır pahalı ajanlar yerine izole alt görevlerde ucuz/hızlı küçük modeller ve kısa ömürlü geçici dallar (ephemeral branches) kullan.",
        "patent_keywords": ["ephemeral execution sandbox", "small language model routing", "spot task workers"],
    },
    28: {
        "en": "Mechanics substitution",
        "tr": "Mekanik sistemin yerine koyma",
        "action": "Hantal metin tabanlı LLM değerlendirmesi yerine 0-çıktı-token'lı olasılıksal System 1 (Jev) + deterministik set kesişimi kullan.",
        "patent_keywords": ["deterministic policy engine", "zero-generation probability classification"],
    },
    29: {
        "en": "Pneumatics and hydraulics",
        "tr": "Pnömatik ve hidrolik (Akışkanlaştırma)",
        "action": "Katı sabit kilitler yerine zaman aşımı olan (TTL) esnek kira kilitleri (lease locks) ve akışkan görev kuyruğu kur.",
        "patent_keywords": ["distributed lease lock", "fluid task queue", "backpressure control"],
    },
    30: {
        "en": "Flexible shells and thin films",
        "tr": "Esnek kabuklar ve ince zarlar",
        "action": "Mevcut kodlama ajanlarını yeniden yazma; önlerine ince, bağımsız bir Pre-Flight Harness katmanı sar.",
        "patent_keywords": ["sidecar policy wrapper", "thin admission middleware"],
    },
    31: {
        "en": "Porous materials",
        "tr": "Gözenekli malzemeler",
        "action": "Ajanlara tüm depo yerine yalnızca izinli dosya yollarına yönelik daraltılmış erişim penceresi aç.",
        "patent_keywords": ["scoped repository view", "least-privilege workspace"],
    },
    32: {
        "en": "Color changes",
        "tr": "Renk değişimi / İşaretleme",
        "action": "Karar durumlarını açık bayraklarla (AUTO_ROUTE, HITL_REQUIRED, BLOCKED_STALE, ESCALATE) ve failure_flags ile etiketle.",
        "patent_keywords": ["telemetry tagging", "structured decision audit log"],
    },
    33: {
        "en": "Homogeneity",
        "tr": "Homojenlik",
        "action": "Tüm ajanların aynı JSON sözleşmesi ve ortak kilit/state şeması üzerinden iletişim kurmasını zorunlu tut.",
        "patent_keywords": ["standardized agent contract", "canonical state schema"],
    },
    34: {
        "en": "Discarding and recovering",
        "tr": "Atma ve yenileme",
        "action": "Bayatlayan (stale) state'i otomatik reddet, güncel git/lock anlık görüntüsünü yeniden yüklemeden yönlendirme yapma.",
        "patent_keywords": ["stale state invalidation", "optimistic cache refresh"],
    },
    35: {
        "en": "Parameter changes",
        "tr": "Parametre değişimi",
        "action": "Risk/bütçe durumuna göre model boyutu, paralellik seviyesi ve onay eşiği (HITL) parametrelerini dinamik değiştir.",
        "patent_keywords": ["adaptive model selection", "dynamic concurrency limit", "cost-tier switching"],
    },
    36: {
        "en": "Phase transitions",
        "tr": "Faz geçişleri",
        "action": "Görev riski eşiği aştığında otomatik paralel yürütme fazından insan onaylı (HITL) sıralı faza kontrollü geçiş yap.",
        "patent_keywords": ["mode-switching controller", "graceful degradation to HITL"],
    },
    37: {
        "en": "Thermal expansion",
        "tr": "Isıl genleşme",
        "action": "Hotspot dosyadaki eşzamanlı talep arttıkça kilit bekleme penceresini veya Tech Lead inceleme hassasiyetini genişlet.",
        "patent_keywords": ["contention-aware backoff", "hotspot throttling"],
    },
    38: {
        "en": "Strong oxidants",
        "tr": "Güçlü oksitleyiciler / Hızlandırılmış ortam",
        "action": "Yalnızca doğrulanmış düşük-riskli izole görevlerde agresif paralel küçük-model yürütmeyi etkinleştir.",
        "patent_keywords": ["verified fast-path parallelization", "speculative isolated execution"],
    },
    39: {
        "en": "Inert atmosphere",
        "tr": "İnert atmosfer / Yalıtılmış ortam",
        "action": "Belirsiz veya yüksek riskli görevleri ana daldan yalıtılmış inert sandbox'ta tut; Tech Lead onayı olmadan birleştirme.",
        "patent_keywords": ["isolated sandbox execution", "zero-data-retention inference"],
    },
    40: {
        "en": "Composite materials",
        "tr": "Kompozit malzemeler",
        "action": "Tek bir LLM'e güvenmek yerine System 1 (Jev) + Deterministik TRIZ 39x39 + Canlı Patent + İnsan Katmanı hibrit mimarisini birleştir.",
        "patent_keywords": ["hybrid neuro-symbolic routing", "deterministic-probabilistic guardrail"],
    },
}


# Authentic Altshuller 39x39 Contradiction Matrix entries: (improving_param_id, worsening_param_id) -> [principle_ids]
# Covers all multi-agent coding vertical pairs plus comprehensive Altshuller engineering rows.
CONTRADICTION_MATRIX: dict[tuple[int, int], list[int]] = {
    # Row 9: Speed (Paralel Yürütme Hızı)
    (9, 13): [28, 33, 1, 18],
    (9, 14): [8, 3, 26, 14],
    (9, 15): [3, 19, 35, 5],
    (9, 19): [8, 15, 35, 38],
    (9, 22): [14, 20, 19, 35],
    (9, 23): [10, 13, 28, 38],
    (9, 24): [13, 26],
    (9, 25): [10, 19, 35, 38],
    (9, 26): [10, 19, 29, 38],
    (9, 27): [11, 35, 27, 28],
    (9, 28): [28, 32, 1, 24],
    (9, 29): [10, 28, 32, 25],
    (9, 30): [1, 28, 35, 23],
    (9, 31): [2, 24, 35, 21],
    (9, 32): [35, 13, 8, 1],
    (9, 33): [32, 28, 13, 12],
    (9, 34): [34, 2, 28, 27],
    (9, 35): [15, 10, 26],
    (9, 36): [10, 28, 4, 34],
    (9, 37): [3, 34, 27, 16],
    (9, 38): [10, 18],
    (9, 39): [10, 35, 19, 38],

    # Row 10: Force (Model Muhakeme Gücü)
    (10, 19): [19, 17, 10],
    (10, 22): [14, 15],
    (10, 25): [10, 37, 36],
    (10, 27): [3, 35, 13, 21],
    (10, 31): [13, 3, 36, 24],
    (10, 36): [26, 35, 10, 18],
    (10, 39): [3, 28, 35, 37],

    # Row 13: Stability (Ana Dal Kararlılığı)
    (13, 9): [33, 15, 28, 18],
    (13, 22): [14, 2, 39, 6],
    (13, 25): [35, 27],
    (13, 27): [1, 35, 10, 18],
    (13, 31): [35, 40, 27, 39],
    (13, 35): [35, 30, 34, 2],
    (13, 36): [2, 35, 22, 26],
    (13, 39): [23, 35, 40, 3],

    # Row 19: Use of Energy (Aktif Token Harcaması)
    (19, 9): [15, 35, 2],
    (19, 22): [12, 22, 15, 24],
    (19, 25): [35, 38, 19, 18],
    (19, 27): [19, 21, 11, 27],
    (19, 31): [2, 35, 6],
    (19, 35): [15, 17, 13, 16],
    (19, 36): [2, 29, 27, 28],
    (19, 38): [32, 2],
    (19, 39): [12, 28, 35],

    # Row 22: Loss of Energy (Token/Bütçe Kaybı)
    (22, 9): [16, 35, 38],
    (22, 24): [19, 10],
    (22, 25): [10, 18, 32, 7],
    (22, 27): [11, 10, 35],
    (22, 31): [21, 35, 2, 22],
    (22, 35): [15, 32, 2],
    (22, 36): [7, 23],
    (22, 38): [2],
    (22, 39): [28, 10, 29, 35],

    # Row 24: Loss of Information (Bağlam / State Kaybı)
    (24, 9): [26, 32],
    (24, 22): [19, 25, 2],
    (24, 25): [24, 26, 28, 32],
    (24, 27): [10, 28, 23],
    (24, 31): [10, 21, 22],
    (24, 35): [10, 26, 28, 32],
    (24, 36): [24, 26, 28, 32],
    (24, 38): [35],
    (24, 39): [13, 23, 15],

    # Row 25: Loss of Time (Merge & Yeniden Çalışma Gecikmesi)
    (25, 9): [10, 35, 38],
    (25, 19): [35, 38, 19, 18],
    (25, 22): [10, 5, 18, 32],
    (25, 24): [24, 26, 28, 32],
    (25, 27): [10, 30, 4],
    (25, 31): [35, 22, 18, 39],
    (25, 35): [35, 28],
    (25, 36): [6, 29],
    (25, 38): [24, 28, 35, 30],
    (25, 39): [10, 37, 36, 5],

    # Row 26: Quantity of Substance (Eşzamanlı Ajan Sayısı)
    (26, 9): [35, 29, 34, 28],
    (26, 22): [7, 18, 25],
    (26, 25): [35, 38, 18, 16],
    (26, 27): [18, 3, 28, 40],
    (26, 31): [3, 35, 40, 39],
    (26, 35): [15, 3, 29],
    (26, 36): [3, 13, 27, 10],
    (26, 39): [13, 29, 3, 27],

    # Row 27: Reliability (Güvenilirlik / Çakışmasızlık)
    (27, 9): [21, 35, 11, 28],
    (27, 19): [21, 11, 27, 19],
    (27, 22): [10, 11, 35],
    (27, 24): [10, 28],
    (27, 25): [10, 30, 4],
    (27, 26): [21, 28, 40, 3],
    (27, 31): [35, 2, 40, 26],
    (27, 35): [13, 35, 8, 24],
    (27, 36): [13, 35, 1],
    (27, 37): [27, 40, 28],
    (27, 38): [11, 13, 27],
    (27, 39): [1, 35, 29, 38],

    # Row 28: Measurement Accuracy (Risk / Maliyet Tahmin Doğruluğu)
    (28, 9): [28, 13, 32, 24],
    (28, 22): [26, 32, 27],
    (28, 25): [24, 34, 28, 32],
    (28, 27): [5, 11, 1, 23],
    (28, 31): [3, 33, 39, 10],
    (28, 35): [13, 35, 2],
    (28, 36): [27, 35, 10, 34],
    (28, 38): [28, 2, 10, 34],
    (28, 39): [10, 34, 28, 32],

    # Row 31: Object-Generated Harmful Factors (Regresyon & Yan Etki)
    (31, 9): [35, 28, 3, 23],
    (31, 22): [21, 35, 2, 22],
    (31, 25): [1, 22],
    (31, 27): [24, 2, 40, 39],
    (31, 35): [35, 1, 22, 39],
    (31, 36): [19, 1, 31],
    (31, 38): [2],
    (31, 39): [22, 35, 18, 39],

    # Row 33: Ease of Operation (HITL Kullanım Kolaylığı)
    (33, 9): [18, 13, 34],
    (33, 22): [2, 19, 13],
    (33, 25): [4, 28, 10, 34],
    (33, 27): [17, 27, 8, 40],
    (33, 31): [32, 26, 12, 17],
    (33, 35): [15, 34, 1, 16],
    (33, 36): [32, 26, 12, 17],
    (33, 38): [1, 34, 12, 3],
    (33, 39): [15, 1, 28],

    # Row 35: Adaptability or Versatility (Model / Ajan Yönlendirme Esnekliği)
    (35, 9): [35, 10, 14],
    (35, 19): [19, 35, 29, 13],
    (35, 22): [18, 15, 1],
    (35, 24): [26, 28, 32, 10],
    (35, 25): [35, 28],
    (35, 26): [3, 35, 15],
    (35, 27): [35, 13, 8, 24],
    (35, 28): [35, 5, 1, 10],
    (35, 31): [35, 2, 40, 26],
    (35, 36): [15, 29, 37, 28],
    (35, 37): [1],
    (35, 38): [27, 34, 35],
    (35, 39): [35, 28, 6, 37],

    # Row 36: Device Complexity (Orkestrasyon Karmaşıklığı)
    (36, 9): [34, 10, 28],
    (36, 22): [10, 35, 13, 2],
    (36, 25): [6, 29],
    (36, 27): [13, 35, 1],
    (36, 31): [19, 1],
    (36, 35): [29, 15, 28, 37],
    (36, 38): [15, 1, 24],
    (36, 39): [12, 17, 28],

    # Row 37: Difficulty of Detecting and Measuring (Semantik Çakışma Tespiti)
    (37, 9): [3, 4, 16, 35],
    (37, 22): [35, 3, 15, 19],
    (37, 25): [18, 28, 32, 9],
    (37, 27): [27, 40, 28, 8],
    (37, 31): [2, 21],
    (37, 35): [1, 15],
    (37, 36): [15, 10, 37, 28],
    (37, 38): [34, 21],
    (37, 39): [35, 18],

    # Row 38: Extent of Automation (Otonom Ajan Derinliği)
    (38, 9): [28, 10],
    (38, 19): [2, 32, 13],
    (38, 22): [23, 28],
    (38, 24): [35, 33],
    (38, 25): [24, 28, 35, 30],
    (38, 26): [35, 13],
    (38, 27): [11, 27, 32],
    (38, 28): [28, 26, 10, 34],
    (38, 31): [2],
    (38, 33): [1, 12, 34, 3],
    (38, 35): [27, 4, 1, 35],
    (38, 36): [15, 24, 10],
    (38, 37): [34, 27, 25],
    (38, 39): [5, 12, 35, 26],

    # Row 39: Productivity (Birim Maliyet Başına Güvenli Görev Verimliliği)
    (39, 9): [10, 35, 19, 38],
    (39, 13): [35, 3, 22, 39],
    (39, 15): [35, 10, 2, 18],
    (39, 19): [35, 10, 38, 19],
    (39, 22): [28, 10, 29, 35],
    (39, 23): [28, 10, 35, 23],
    (39, 24): [13, 15, 23],
    (39, 25): [10, 37, 36, 5],
    (39, 26): [35, 38],
    (39, 27): [1, 35, 10, 38],
    (39, 28): [1, 10, 34, 28],
    (39, 29): [18, 10, 32, 1],
    (39, 30): [22, 35, 13, 24],
    (39, 31): [35, 22, 18, 39],
    (39, 32): [35, 28, 2, 24],
    (39, 33): [1, 28, 7, 10],
    (39, 34): [1, 32, 10, 25],
    (39, 35): [1, 35, 28, 37],
    (39, 36): [12, 17, 28, 24],
    (39, 37): [35, 18, 27, 2],
    (39, 38): [5, 12, 35, 26],
}


# Mapping between Jev choice option keys and Altshuller parameter IDs
JEV_IMPROVING_OPTION_TO_PARAM: dict[str, int] = {
    "param_9_parallel_speed": 9,
    "param_39_task_productivity": 39,
    "param_38_agent_autonomy": 38,
    "param_35_routing_adaptability": 35,
}

JEV_WORSENING_OPTION_TO_PARAM: dict[str, int] = {
    "param_27_merge_reliability": 27,
    "param_22_token_budget_loss": 22,
    "param_36_orchestration_complexity": 36,
    "param_31_regression_harm": 31,
}


@dataclass(frozen=True)
class PatentSearchSeed:
    """Phase 2 contract for live patent scanning (Lens.org / EPO / Google Patents)."""

    principle_id: int
    principle_name: str
    boolean_query: str
    cpc_hints: list[str]
    target_sources: list[str]


class PatentScannerHook(Protocol):
    """Phase 2 integration hook for live patent MCP/API adapters."""

    def scan(self, seeds: list[PatentSearchSeed]) -> dict[str, Any]:
        ...


class Phase1PatentStubHook:
    """Phase 1 clean stub: returns query seeds without external network calls."""

    def scan(self, seeds: list[PatentSearchSeed]) -> dict[str, Any]:
        return {
            "status": "PHASE_2_HOOK_READY",
            "live_scan_executed": False,
            "target_providers": ["lens.org", "epo_ops", "google_patents"],
            "query_seeds": [asdict(s) for s in seeds],
        }


def build_patent_query_seeds(
    improving_id: int,
    worsening_id: int,
    principle_ids: list[int],
    context_tags: list[str] | None = None,
) -> list[PatentSearchSeed]:
    """Deterministically generate structured patent search seeds for Phase 2."""
    domain_anchor = '("multi-agent" OR "concurrent software" OR "distributed version control")'
    extra = ""
    if context_tags:
        clean_tags = [t.strip() for t in context_tags if t.strip()]
        if clean_tags:
            tag_expr = " OR ".join(f'"{t}"' for t in clean_tags[:3])
            extra = f" AND ({tag_expr})"

    cpc_hints = ["G06F8/71", "G06F9/52", "G06F9/50"]
    if worsening_id in (22, 19):
        cpc_hints.append("G06N3/04")
    if improving_id in (9, 39) or worsening_id in (27, 31):
        cpc_hints.append("H04L67/10")

    seeds: list[PatentSearchSeed] = []
    for pid in principle_ids:
        principle = INVENTIVE_PRINCIPLES[pid]
        kw_expr = " OR ".join(f'"{kw}"' for kw in principle["patent_keywords"])
        query = f"{domain_anchor} AND ({kw_expr}){extra}"
        seeds.append(
            PatentSearchSeed(
                principle_id=pid,
                principle_name=f"#{pid} {principle['en']} ({principle['tr']})",
                boolean_query=query,
                cpc_hints=list(dict.fromkeys(cpc_hints)),
                target_sources=["lens.org", "epo_ops", "google_patents"],
            )
        )
    return seeds


def resolve_contradiction(
    improving_id: int,
    worsening_id: int,
    context_tags: list[str] | None = None,
    patent_hook: PatentScannerHook | None = None,
) -> dict[str, Any]:
    """Deterministically resolve an Altshuller 39x39 contradiction pair.

    Never lets an LLM invent TRIZ principles; performs exact table lookup.
    """
    if improving_id not in TRIZ_PARAMETERS:
        raise ValueError(f"Invalid improving TRIZ parameter ID: {improving_id}")
    if worsening_id not in TRIZ_PARAMETERS:
        raise ValueError(f"Invalid worsening TRIZ parameter ID: {worsening_id}")
    if improving_id == worsening_id:
        raise ValueError("Improving and worsening TRIZ parameters must differ.")

    principle_ids = CONTRADICTION_MATRIX.get((improving_id, worsening_id))
    lookup_mode = "EXACT_ALTSHULLER_39X39"
    if not principle_ids:
        # Authentic symmetric fallback check or deterministic empty-cell handling
        reverse_ids = CONTRADICTION_MATRIX.get((worsening_id, improving_id))
        if reverse_ids:
            principle_ids = reverse_ids
            lookup_mode = "SYMMETRIC_ALTSHULLER_39X39"
        else:
            return {
                "lookup_mode": "ALTSHULLER_EMPTY_CELL",
                "improving": {"id": improving_id, **TRIZ_PARAMETERS[improving_id]},
                "worsening": {"id": worsening_id, **TRIZ_PARAMETERS[worsening_id]},
                "principles": [],
                "patent_hook_result": None,
            }

    principles_payload = []
    for pid in principle_ids:
        p = INVENTIVE_PRINCIPLES[pid]
        principles_payload.append(
            {
                "id": pid,
                "name_en": p["en"],
                "name_tr": p["tr"],
                "architectural_action": p["action"],
                "patent_keywords": p["patent_keywords"],
            }
        )

    seeds = build_patent_query_seeds(
        improving_id=improving_id,
        worsening_id=worsening_id,
        principle_ids=principle_ids,
        context_tags=context_tags,
    )
    hook = patent_hook or Phase1PatentStubHook()
    patent_result = hook.scan(seeds)

    return {
        "lookup_mode": lookup_mode,
        "matrix_cell": [improving_id, worsening_id],
        "improving": {"id": improving_id, **TRIZ_PARAMETERS[improving_id]},
        "worsening": {"id": worsening_id, **TRIZ_PARAMETERS[worsening_id]},
        "principles": principles_payload,
        "patent_hook_result": patent_result,
    }

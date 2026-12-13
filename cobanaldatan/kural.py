"""Bulunan tünel alan adları için Cloudflare Gateway DNS kuralları üretir.

Sunumdaki slayt 22: "Alan adı çözülmezse tünel açılmaz. Bağlantıdan önce engelle."
Üç eylem: alan adına göre engelle, kategoriye göre engelle, yanıtı değiştir.
Çıktı, Gateway API'sine (POST /accounts/{id}/gateway/rules) gönderilebilecek JSON'dur.
"""

from __future__ import annotations

import json
import re

from .analiz import AlanOzeti


def gateway_kurallari(bulgular: list[AlanOzeti], gozlem_modu: bool = False) -> list[dict]:
    kurallar = []
    for b in bulgular:
        if b.karar != "TÜNEL":
            continue
        desen = r".*\." + re.escape(b.alan)
        kurallar.append({
            "name": f"Cobanaldatan - DNS tuneli engelle: {b.alan}",
            "description": f"Puan {b.puan}/100. " + "; ".join(b.nedenler),
            "action": "allow" if gozlem_modu else "block",
            "enabled": True,
            "filters": ["dns"],
            "traffic": f'dns.fqdn matches "{desen}" or dns.fqdn == "{b.alan}"',
        })
    # Yedek savunma: kategoriye göre (sunumdaki 2. eylem). Kategori kimlikleri
    # hesaba göre değişebilir; Cloudflare panelinden doğrula.
    kurallar.append({
        "name": "Cobanaldatan - Yeni gorulen ve DGA alan adlarini engelle",
        "action": "block",
        "enabled": False,
        "filters": ["dns"],
        "traffic": "any(dns.security_category[*] in {169 177})",
        "description": "DGA / yeni kaydedilmiş alan adları. Kimlikleri doğrulayıp etkinleştir.",
    })
    return kurallar


def json_yaz(kurallar: list[dict]) -> str:
    return json.dumps(kurallar, ensure_ascii=False, indent=2)

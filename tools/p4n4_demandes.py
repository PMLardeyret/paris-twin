"""P4-nuit-4 (EXP-024) : demandes derivees de DIAGNOSTIC (hors depot, jamais de calage).

A partir de la demande NON gelee `demand/provisional_couches_p4n2_s20261229.parquet` :
- sans_bois : sans les trajets dont la zone d'origine OU de destination est une porte du bois
  de Vincennes (P03, P14, P32, P36, P37 ; liste de S5_blocage_v1) ;
- alea_meme_n : meme nombre de trajets retires au hasard (graine 1), temoin de volume.
Usage : python tools/p4n4_demandes.py <demande> <dossier_sortie>. Ecrit aussi demandes.json (SHA).
"""

import hashlib
import json
import sys
from pathlib import Path

import polars as pl

BOIS = ["P03", "P14", "P32", "P36", "P37"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    d = pl.read_parquet(src)
    garde = ~(pl.col("origin_zone").is_in(BOIS) | pl.col("dest_zone").is_in(BOIS))
    sans = d.filter(garde)
    n_ret = d.height - sans.height
    alea = d.with_row_index("_i").sample(n=sans.height, seed=1, shuffle=False)
    alea = alea.sort("_i").drop("_i")
    res = {
        "source": str(src),
        "source_sha256": sha(src),
        "n_source": d.height,
        "portes_bois": BOIS,
        "n_retires": n_ret,
    }
    for nom, x in (("sans_bois", sans), ("alea_meme_n", alea)):
        f = out / f"{nom}.parquet"
        if f.exists():
            raise SystemExit(f"refus : {f} existe")
        x.write_parquet(f)
        res[nom] = {"fichier": str(f), "n": x.height, "sha256": sha(f)}
    (out / "demandes.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

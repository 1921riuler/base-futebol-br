"""Exporta as tabelas de análise do futebol.duckdb para exports/ (Parquet e CSV).

Só sai o que é métrica calculada por este projeto (schema "analise"). As tabelas core e staging
reproduzem o dado bruto da API-Football, que os termos de uso não permitem redistribuir,
e por isso ficam de fora.

Uso: python scripts/exportar.py   (depois de dbt build)
"""
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "exports"


def main() -> None:
    SAIDA.mkdir(exist_ok=True)
    con = duckdb.connect(str(RAIZ / "futebol.duckdb"), read_only=True)
    tabelas = [
        r[0]
        for r in con.execute(
            "select table_name from information_schema.tables "
            "where table_schema = 'analise' order by 1"
        ).fetchall()
    ]
    for t in tabelas:
        for fmt, opcoes in (("parquet", "format parquet"), ("csv", "format csv, header true")):
            destino = (SAIDA / f"{t}.{fmt}").as_posix()
            con.execute(f"copy analise.{t} to '{destino}' ({opcoes})")
        linhas = con.execute(f"select count(*) from analise.{t}").fetchall()[0][0]
        print(f"{t}: {linhas} linhas")
    con.close()


if __name__ == "__main__":
    main()

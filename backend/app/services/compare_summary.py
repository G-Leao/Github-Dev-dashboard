"""Resumo determinístico da comparação (Fase 3 do docs/PLANO.md).

Quando a opinião da IA está indisponível — sem chave configurada, cota
atingida, erro do provedor ou visitante deslogado — a tela Comparar mostra
este resumo, gerado só dos números já calculados para a tabela. Ele é
rotulado como "sem IA" no front e nunca finge ser opinião do modelo:
conta em quantas métricas comparáveis cada lado lidera, lista as
diferenças com os valores, aponta linguagens em comum e o contexto da
idade das contas, sem declarar vencedor absoluto.
"""

from typing import Any


def _fmt(value: float) -> str:
    if isinstance(value, float) and not value.is_integer():
        return f"{value:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{int(value):,}".replace(",", ".")


def _numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def summarize(
    names: list[str],
    rows: list[dict],
    *,
    languages: list[list[dict]] | None = None,
    account_age_days: list[int | None] | None = None,
) -> dict | None:
    """Resumo dos dois lados a partir das linhas da tabela de comparação.

    Devolve ``None`` quando não há métrica comparável (ex.: um lado falhou
    e os valores vieram ``None``), para o front simplesmente não exibir o
    painel em vez de mostrar um resumo vazio.
    """
    comparable = [
        row
        for row in rows
        if row.get("better") in ("higher", "lower")
        and len(row.get("values") or []) == 2
        and all(_numeric(v) for v in row["values"])
    ]
    if not comparable:
        return None

    wins: list[list[str]] = [[], []]
    ties: list[str] = []
    differences: list[tuple[float, str]] = []
    for row in comparable:
        a, b = row["values"]
        label = row["label"]
        if a == b:
            ties.append(label)
            differences.append((0.0, f"{label}: empate em {_fmt(a)}."))
            continue
        leader = 0 if (a > b) == (row["better"] == "higher") else 1
        wins[leader].append(label)
        # Diferença relativa só ordena a lista; o texto mostra os valores crus.
        scale = max(abs(a), abs(b), 1)
        differences.append(
            (abs(a - b) / scale, f"{label}: {names[0]} {_fmt(a)} × {names[1]} {_fmt(b)} — lidera {names[leader]}.")
        )

    lines: list[str] = []
    total = len(comparable)
    score = f"{names[0]} lidera em {len(wins[0])} de {total} métricas comparáveis; {names[1]}, em {len(wins[1])}"
    if ties:
        score += f"; empate em {len(ties)} ({', '.join(ties)})"
    lines.append(score + ".")
    lines.extend(text for _, text in sorted(differences, key=lambda d: d[0], reverse=True))

    if languages and len(languages) == 2:
        langs_a = [item["name"] for item in languages[0] if item.get("name")]
        langs_b = [item["name"] for item in languages[1] if item.get("name")]
        common = [name for name in langs_a if name in langs_b]
        only_a = [name for name in langs_a if name not in langs_b]
        only_b = [name for name in langs_b if name not in langs_a]
        if common:
            lines.append(f"Linguagens principais em comum: {', '.join(common)}.")
        if only_a or only_b:
            parts = []
            if only_a:
                parts.append(f"só {names[0]}: {', '.join(only_a)}")
            if only_b:
                parts.append(f"só {names[1]}: {', '.join(only_b)}")
            lines.append("Linguagens principais de um lado só — " + "; ".join(parts) + ".")

    if account_age_days and len(account_age_days) == 2 and all(_numeric(v) for v in account_age_days):
        diff_days = int(account_age_days[0]) - int(account_age_days[1])
        if abs(diff_days) >= 365:
            older = names[0] if diff_days > 0 else names[1]
            years = abs(diff_days) / 365
            years_text = "cerca de 1 ano" if years < 1.5 else f"cerca de {_fmt(round(years))} anos"
            lines.append(
                f"Contexto: {older} está no GitHub há {years_text} a mais; contas mais antigas "
                "tendem a acumular mais seguidores, repositórios e estrelas."
            )

    return {
        "lines": lines,
        "wins": [len(wins[0]), len(wins[1])],
        "ties": ties,
        "compared": total,
        "note": (
            "Resumo calculado dos números da tabela, sem IA. Liderar em mais métricas não é um "
            "veredito: cada métrica pesa conforme o objetivo, e notas de apresentação/saúde medem "
            "sinais estruturais, não a qualidade do código."
        ),
    }

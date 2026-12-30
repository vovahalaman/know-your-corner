"""Build data/tenant_law.json: retrievable Portuguese residential lease law passages."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE if (HERE / "contract_rules.json").exists() else HERE.parent

CODIGO_CIVIL_URL = "https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1966-34509075"
NRAU_URL = "https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2006-34578375"
LEI_56_2023_URL = "https://diariodarepublica.pt/dr/detalhe/lei/56-2023-222477692"
DL_160_2006_URL = "https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2006-162450421"

PASSAGES = [
    {
        "id": "cc-1022-1023",
        "law": "Código Civil",
        "article": "Arts. 1022.º e 1023.º",
        "title": "Definition of lease (arrendamento)",
        "topics": [
            "lease", "rental", "contract", "definition", "locacao", "arrendamento", "contrato", "senhorio", "inquilino",
        ],
        "summary": (
            "A lease (locação) is a contract where one party grants temporary enjoyment of property in exchange "
            "for payment. When the property is immovable (an apartment, house, or room), it is called arrendamento."
        ),
        "excerpt": (
            "Art. 1022.º: Locação é o contrato pelo qual uma das partes se obriga a proporcionar à outra o gozo "
            "temporário de uma coisa, mediante retribuição. Art. 1023.º: A locação diz-se arrendamento quando "
            "versa sobre coisa imóvel."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1031-1032",
        "law": "Código Civil",
        "article": "Arts. 1031.º e 1032.º",
        "title": "Landlord obligations: delivery, quiet enjoyment, and defects",
        "topics": [
            "landlord", "duties", "obligations", "quiet enjoyment", "defects", "vicios", "entrega", "gozo", "senhorio",
        ],
        "summary": (
            "The landlord must deliver the property to the tenant and ensure peaceful enjoyment for the agreed "
            "purpose throughout the lease. If the property has defects that prevent or seriously reduce its "
            "intended use, the landlord is in breach unless the tenant knew about them when signing."
        ),
        "excerpt": (
            "Art. 1031.º: São obrigações do locador: a) Entregar ao locatário a coisa locada; "
            "b) Assegurar-lhe o gozo desta para os fins a que a coisa se destina."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1036",
        "law": "Código Civil",
        "article": "Art. 1036.º",
        "title": "Urgent repairs carried out by the tenant",
        "topics": [
            "urgent", "repairs", "maintenance", "reimbursement", "obras", "urgentes", "reparacoes", "reembolso",
            "leak", "heating", "broken", "boiler",
        ],
        "summary": (
            "If the landlord is late doing repairs they are responsible for and the work is urgent (cannot wait "
            "without serious harm), the tenant may carry out the repairs themselves and claim reimbursement. "
            "For extremely urgent repairs, the tenant can act immediately and notify the landlord at the same time."
        ),
        "excerpt": (
            "Art. 1036.º: Se o locador estiver em mora quanto à obrigação de fazer reparações ou outras despesas, "
            "e umas ou outras, pela sua urgência, se não compadecerem com as delongas do procedimento judicial, "
            "tem o locatário a possibilidade de fazê-las extrajudicialmente, com direito ao seu reembolso."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1038",
        "law": "Código Civil",
        "article": "Art. 1038.º",
        "title": "Tenant duties and landlord access / inspection",
        "topics": [
            "tenant", "duties", "obligations", "landlord", "entry", "enter", "access", "inspection", "visit",
            "privacy", "notice", "without notice", "exame", "visita", "entrar", "chave", "keys", "notify", "return",
        ],
        "summary": (
            "The tenant must pay rent, allow the landlord to inspect the property, use it prudently for the "
            "agreed purpose, notify the landlord of defects or third-party claims, not sublet without permission, "
            "and return the property at the end. While the tenant must permit inspection, the landlord cannot "
            "enter arbitrarily without notice or violate the tenant's home privacy."
        ),
        "excerpt": (
            "Art. 1038.º: São obrigações do locatário: a) Pagar a renda ou aluguer; b) Facultar ao locador o "
            "exame da coisa locada; c) Não aplicar a coisa a fim diverso daqueles a que ela se destina; "
            "f) Não proporcionar a outrem o gozo total ou parcial da coisa sem autorização; h) Avisar "
            "imediatamente o locador de vícios; i) Restituir a coisa locada findo o contrato."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1041",
        "law": "Código Civil",
        "article": "Art. 1041.º n.os 1 e 2",
        "title": "Late rent payment penalty (20%) and 8-day grace period",
        "topics": [
            "late", "fee", "penalty", "delay", "grace", "period", "mora", "atraso", "indemnizacao", "multa",
            "20%", "8 days", "overdue", "unpaid",
        ],
        "summary": (
            "If the tenant pays rent late, the landlord may demand an indemnity equal to 20% of the amount owed "
            "in addition to the overdue rent. However, if the tenant pays within 8 days of the due date, the "
            "landlord loses the right to the 20% penalty and cannot terminate the lease for that delay."
        ),
        "excerpt": (
            "Art. 1041.º n.º 1: Constituindo-se o locatário em mora, o locador tem o direito de exigir, além das "
            "rendas em atraso, uma indemnização igual a 20% do que for devido. N.º 2: Cessa o direito à "
            "indemnização ou à resolução do contrato se o locatário fizer cessar a mora no prazo de oito dias."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1069",
        "law": "Código Civil",
        "article": "Art. 1069.º",
        "title": "Written form of urban lease contracts",
        "topics": [
            "written", "form", "verbal", "oral", "contract", "proof", "escrito", "forma", "prova", "sem contrato",
        ],
        "summary": (
            "Urban leases must be made in writing. Even if there is no signed written contract, a tenant who "
            "was not at fault for the missing document can still prove the lease exists (for example, through "
            "bank transfers, rent receipts, or utility bills) if they have lived there and paid rent."
        ),
        "excerpt": (
            "Art. 1069.º n.º 1: O contrato de arrendamento urbano deve ser celebrado por escrito. "
            "N.º 2: Na falta de redução a escrito do contrato que não seja imputável ao arrendatário, este pode "
            "provar a existência de título por qualquer forma admitida em direito."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1070-dl160",
        "law": "Código Civil / Decreto-Lei n.º 160/2006",
        "article": "Código Civil Art. 1070.º; DL n.º 160/2006 Arts. 2.º e 5.º",
        "title": "Habitation licence (licença de utilização) and required contract elements",
        "topics": [
            "habitation", "licence", "license", "licenca", "utilizacao", "mandatory", "elements", "nif", "address",
            "parties", "requisitos", "contrato", "pre-1951",
        ],
        "summary": (
            "Urban residential leases may only be signed for buildings with a valid habitation licence "
            "(licença de utilização), unless exempt because the building was built before 1951 (before RGEU). "
            "Written leases must state the identity of both parties, property address, rent amount, date, and "
            "the habitation licence number (or exemption)."
        ),
        "excerpt": (
            "DL n.º 160/2006 Art. 5.º: Só podem ser objeto de arrendamento urbano os edifícios ou suas frações "
            "cuja aptidão para o fim pretendido pelo contrato seja atestada pela licença de utilização (salvo "
            "construção anterior à entrada em vigor do RGEU em 1951)."
        ),
        "source_url": DL_160_2006_URL,
    },
    {
        "id": "cc-1074",
        "law": "Código Civil",
        "article": "Art. 1074.º",
        "title": "Maintenance works, repairs, and normal wear",
        "topics": [
            "repairs", "maintenance", "works", "conservacao", "obras", "reparacoes", "wear", "damage", "mold",
            "plumbing", "appliances", "landlord", "tenant",
        ],
        "summary": (
            "The landlord is responsible for ordinary and extraordinary maintenance works (obras de conservação) "
            "unless the contract states otherwise. The tenant may only carry out works when authorised by the "
            "contract, by written permission from the landlord, or in urgent cases under Art. 1036.º. Minor "
            "deteriorations from prudent, normal use are permitted (Art. 1043.º / 1073.º)."
        ),
        "excerpt": (
            "Art. 1074.º n.º 1: Cabe ao senhorio executar todas as obras de conservação, ordinárias ou "
            "extraordinárias, requeridas pelas leis vigentes ou pelo fim do contrato, salvo estipulação em contrário."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1075",
        "law": "Código Civil",
        "article": "Art. 1075.º",
        "title": "Rent payment due date and default rule",
        "topics": [
            "rent", "due", "date", "payment", "first", "working", "day", "vencimento", "renda", "pagamento",
            "dia", "prazo",
        ],
        "summary": (
            "Rent is normally paid monthly. Unless the contract sets another due date, the first month's rent "
            "is due when signing the contract and each following month's rent is due on the first working day "
            "of the month immediately preceding the one it relates to (many contracts specify a day of the same month)."
        ),
        "excerpt": (
            "Art. 1075.º n.º 2: Na falta de convenção em contrário, se as rendas estiverem em correspondência com "
            "os meses do calendário gregoriano, a primeira vencer-se-á no momento da celebração do contrato e cada "
            "uma das restantes no 1.º dia útil do mês imediatamente anterior àquele a que diga respeito."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1076-1",
        "law": "Código Civil",
        "article": "Art. 1076.º n.º 1 (Lei n.º 56/2023)",
        "title": "Maximum advance rent (2 months)",
        "topics": [
            "advance", "rent", "upfront", "prepaid", "antecipacao", "rendas", "antecipadas", "maximum", "limit",
            "cap", "two months", "2 months", "1076",
        ],
        "summary": (
            "Payment of rent in advance requires a written agreement and cannot exceed 2 months of rent. "
            "This limit is mandatory and separate from the security deposit (caução) limit."
        ),
        "excerpt": (
            "Art. 1076.º n.º 1 (redação da Lei n.º 56/2023): O pagamento da renda pode ser antecipado, havendo "
            "acordo escrito, por período não superior a dois meses."
        ),
        "source_url": LEI_56_2023_URL,
    },
    {
        "id": "cc-1076-2",
        "law": "Código Civil",
        "article": "Art. 1076.º n.º 2 (Lei n.º 56/2023)",
        "title": "Maximum security deposit / caução (2 months)",
        "topics": [
            "deposit", "security", "caucao", "maximum", "limit", "cap", "two months", "2 months", "refund",
            "return", "1076", "guarantee",
        ],
        "summary": (
            "Since the 2023 housing law (Lei n.º 56/2023), a security deposit (caução) can be at most 2 months "
            "of rent. This is a mandatory cap: the landlord cannot legally require a larger deposit, though "
            "advance rent (also capped at 2 months under n.º 1) is counted separately."
        ),
        "excerpt": (
            "Art. 1076.º n.º 2 (redação da Lei n.º 56/2023): As partes podem caucionar, por qualquer das formas "
            "legalmente previstas, o cumprimento das obrigações respetivas, até ao valor correspondente a duas rendas."
        ),
        "source_url": LEI_56_2023_URL,
    },
    {
        "id": "cc-1077-nrau-24",
        "law": "Código Civil / NRAU",
        "article": "Código Civil Art. 1077.º; NRAU Art. 24.º",
        "title": "Annual rent increases and official coefficient",
        "topics": [
            "rent", "increase", "raise", "update", "coefficient", "inflation", "atualizacao", "aumento",
            "coeficiente", "annual", "yearly", "30 days", "1077",
        ],
        "summary": (
            "Parties may agree in writing on how rent is updated. If they do not, rent can only be raised once "
            "a year using the official government coefficient published in Diário da República (1.0256, i.e. "
            "+2.56%, for 2027), starting at least 1 year after the lease begins and with at least 30 days' "
            "written notice from the landlord."
        ),
        "excerpt": (
            "Art. 1077.º n.º 2: Na falta de estipulação, aplica-se o coeficiente de atualização anual publicado "
            "em Diário da República; a primeira atualização pode ser exigida um ano após a vigência do contrato, "
            "mediante comunicação escrita com antecedência mínima de 30 dias."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1083",
        "law": "Código Civil",
        "article": "Art. 1083.º",
        "title": "Termination for breach / eviction for unpaid rent (resolução)",
        "topics": [
            "eviction", "evict", "breach", "termination", "unpaid", "rent", "despejo", "resolucao",
            "incumprimento", "3 months", "late", "kick out", "1083",
        ],
        "summary": (
            "Either party may terminate (resolver) the contract for a serious breach that makes keeping the "
            "lease unenforceable. For unpaid rent, the landlord can terminate if the tenant is 3 months or more "
            "in arrears, or pays more than 8 days late more than 4 times within 12 months."
        ),
        "excerpt": (
            "Art. 1083.º n.os 3 e 4: É inexigível ao senhorio a manutenção do arrendamento em caso de mora igual "
            "ou superior a três meses no pagamento da renda, ou de mora superior a oito dias, no pagamento da "
            "renda, por mais de quatro vezes, seguidas ou interpoladas, num período de 12 meses."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1088-1089",
        "law": "Código Civil",
        "article": "Arts. 1088.º, 1089.º e 1062.º",
        "title": "Subletting (subarrendamento) rules and written authorization",
        "topics": [
            "sublet", "subletting", "sublease", "subarrendamento", "subarrendar", "authorization", "permission",
            "written", "owner", "senhorio", "20%", "1088",
        ],
        "summary": (
            "A tenant may only sublet a property or room with the owner's written authorization (or later "
            "written ratification). Under Art. 1062.º, the sub-rent cannot exceed the main rent by more than "
            "20% unless agreed with the landlord. Without the owner's authorization, the owner may terminate "
            "the main lease and not recognise the sublease."
        ),
        "excerpt": (
            "Art. 1088.º n.º 1: A autorização para subarrendar o prédio deve ser dada por escrito. "
            "Art. 1062.º: O sublocador não pode cobrar do sublocatário renda superior ou proporcionalmente "
            "superior à que é devida pelo contrato de locação, aumentada de 20%."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1094-1095",
        "law": "Código Civil",
        "article": "Arts. 1094.º e 1095.º n.os 2 e 3",
        "title": "Minimum lease duration (1 year) and temporary student exception",
        "topics": [
            "duration", "term", "length", "minimum", "1 year", "short", "semester", "erasmus", "student",
            "studies", "temporary", "transitory", "prazo", "minimo", "transitorio", "estudos", "educacao", "1095",
        ],
        "summary": (
            "Fixed-term residential leases must last at least 1 year and at most 30 years. The main exception "
            "for students is leases for special temporary purposes (fins especiais transitórios), such as "
            "education, studies, or Erasmus—which can be shorter than 1 year only if the temporary purpose is "
            "expressly stated in the contract."
        ),
        "excerpt": (
            "Art. 1095.º n.os 2 e 3: O prazo referido no número anterior não pode ser inferior a um nem superior "
            "a 30 anos. O limite mínimo previsto no número anterior não se aplica aos contratos para habitação "
            "não permanente ou para fins especiais transitórios, designadamente por motivos profissionais, de "
            "educação e formação ou turísticos, neles exarados."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1096-1097",
        "law": "Código Civil",
        "article": "Arts. 1096.º e 1097.º n.os 1 e 3",
        "title": "Automatic renewal and landlord's notice to stop renewal",
        "topics": [
            "renewal", "renew", "automatic", "landlord", "notice", "oppose", "nonrenewal", "non-renewal",
            "renovacao", "oposicao", "senhorio", "pre-aviso", "240", "120", "60", "3 years", "1096", "1097",
        ],
        "summary": (
            "Unless the contract states otherwise (or is a temporary/transitory lease), fixed-term residential "
            "leases renew automatically. To oppose renewal, the landlord must give written notice: 240 days "
            "(term >= 6 years), 120 days (1 to <6 years), 60 days (6 months to <1 year), or one-third of the "
            "term (under 6 months). For standard residential leases, landlord opposition generally only takes "
            "effect after 3 years from the start (Art. 1097.º n.º 3)."
        ),
        "excerpt": (
            "Art. 1097.º n.º 1: O senhorio pode impedir a renovação automática do contrato mediante comunicação "
            "ao arrendatário com a antecedência mínima seguinte: a) 240 dias (>= 6 anos); b) 120 dias (1 a <6 "
            "anos); c) 60 dias (6 meses a <1 ano); d) Um terço do prazo (<6 meses)."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "cc-1098",
        "law": "Código Civil",
        "article": "Art. 1098.º n.os 1, 3 e 6",
        "title": "Tenant's notice to stop renewal or leave early (denúncia)",
        "topics": [
            "leave", "early", "break", "cancel", "terminate", "termination", "exit", "notice", "lock-in",
            "minimum stay", "nonrenewal", "non-renewal", "denuncia", "oposicao", "sair", "pre-aviso",
            "120", "90", "60", "one third", "um terco", "1098",
        ],
        "summary": (
            "To stop automatic renewal (n.º 1), the tenant must give notice of 120 days (term >= 6 years), "
            "90 days (1 to <6 years), 60 days (6 months to <1 year), or one-third of the term (under 6 months). "
            "To leave early before the end (denúncia, n.º 3), after one-third of the initial term has passed, "
            "the tenant may terminate at any time with 120 days' notice (term >= 1 year) or 60 days (shorter "
            "term). Leaving without proper notice still requires paying rent for the notice period (n.º 6)."
        ),
        "excerpt": (
            "Art. 1098.º n.º 3: Sem prejuízo do disposto no número seguinte, decorrido um terço do prazo de "
            "duração inicial do contrato ou da sua renovação, o arrendatário pode denunciá-lo a todo o tempo, "
            "mediante comunicação ao senhorio com a antecedência mínima de: a) 120 dias (prazo >= 1 ano); "
            "b) 60 dias (prazo < 1 ano)."
        ),
        "source_url": CODIGO_CIVIL_URL,
    },
    {
        "id": "nrau-9-10",
        "law": "NRAU (Lei n.º 6/2006)",
        "article": "Arts. 9.º e 10.º",
        "title": "How to send legal notices (registered letter with receipt)",
        "topics": [
            "notice", "letter", "email", "whatsapp", "written", "registered", "mail", "communication",
            "comunicacao", "carta", "registada", "aviso de rececao", "nrau", "send", "cancel",
        ],
        "summary": (
            "Formal legal notices between landlord and tenant (such as ending a lease, opposing renewal, or "
            "updating rent) must be in writing and signed, sent by registered mail with acknowledgement of "
            "receipt (carta registada com aviso de receção), or handed over in person with a signed copy. "
            "WhatsApp or plain email generally does not replace this unless the contract validly provides for it."
        ),
        "excerpt": (
            "NRAU Art. 9.º n.º 1: Salvo disposição da lei em contrário, as comunicações legalmente exigíveis "
            "entre as partes relativas a cessação do contrato de arrendamento, atualização da renda e obras são "
            "realizadas mediante escrito assinado pelo declarante e remetido por carta registada com aviso de receção."
        ),
        "source_url": NRAU_URL,
    },
    {
        "id": "nrau-financas-receipts",
        "law": "NRAU / Código do Imposto do Selo / CIRS",
        "article": "CIS Art. 60.º; CIRS Art. 115.º n.º 5",
        "title": "Registering the lease with Finanças and electronic rent receipts",
        "topics": [
            "financas", "tax", "registration", "register", "modelo 2", "receipt", "receipts", "recibo",
            "recibos", "eletronico", "portal das financas", "nif", "irs", "cash", "illegal", "undeclared",
        ],
        "summary": (
            "Landlords must register urban lease contracts with the Portuguese Tax Authority (Autoridade "
            "Tributária / Portal das Finanças, Modelo 2) by the end of the month following the start of the "
            "lease and issue electronic rent receipts (recibos de renda eletrónicos) for each payment. Tenants "
            "can check their registered leases on Portal das Finanças and report/register a lease if the landlord fails to."
        ),
        "excerpt": (
            "CIS Art. 60.º e CIRS Art. 115.º: Os locadores são obrigados a comunicar à Autoridade Tributária os "
            "contratos de arrendamento até ao fim do mês seguinte ao do início do arrendamento e a emitir recibo "
            "de renda eletrónico no Portal das Finanças."
        ),
        "source_url": NRAU_URL,
    },
]


def main() -> None:
    ap = argparse.ArgumentParser(description="Build data/tenant_law.json from curated Portuguese lease law passages.")
    ap.add_argument("--out", default=str(DATA / "tenant_law.json"))
    args = ap.parse_args()

    out = {
        "_meta": {
            "version": 1,
            "checked_on": "2026-12-30",
            "scope": "Residential leases (arrendamento urbano para habitação) in Portugal.",
            "disclaimer": (
                "General information based on Portuguese statutory law, not legal advice. "
                "For advice on your situation, ask your university's housing office or a lawyer."
            ),
            "reform_note": (
                "A government reform proposal would raise the advance-rent limit to three months and remove "
                "the deposit limit; it is not law yet."
            ),
            "sources": {
                "codigo_civil": CODIGO_CIVIL_URL,
                "nrau": NRAU_URL,
                "lei_56_2023": LEI_56_2023_URL,
                "dl_160_2006": DL_160_2006_URL,
            },
        },
        "passages": PASSAGES,
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(PASSAGES)} passages written -> {args.out}")


if __name__ == "__main__":
    main()
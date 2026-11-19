"""Build the one-page Spanish coauthor update with the existing report typography."""
from pathlib import Path

import reportlab
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from render_coauthor_report import HEIGHT, LEFT, OUTPUT, WIDTH, linked, paragraph


def main():
    for name, font in (("Nota", "Vera.ttf"), ("NotaB", "VeraBd.ttf")):
        pdfmetrics.registerFont(TTFont(name, str(Path(reportlab.__file__).parent / "fonts" / font)))
    title = "Qué podemos comprobar con un primer recibo"
    OUTPUT.mkdir(parents=True, exist_ok=True)
    pdf = Canvas(str(OUTPUT / "nota-diego-2026-11-19.pdf"), pagesize=(WIDTH, HEIGHT),
                 invariant=True, pageCompression=1)
    pdf.setTitle(title)
    pdf.setAuthor("Proyecto de incentivos de liquidez")
    y = paragraph(pdf, "Polymarket International   ·   Nota para Diego   ·   19 de noviembre de 2026",
                  HEIGHT - 49, 9.2, 13) - 9
    y = paragraph(pdf, title, y, 15.5, 20, True) - 13
    y = paragraph(pdf, "Propongo empezar por una transacción ya descrita en la literatura. "
                  "La comparación cuesta cero y nos dirá si leemos bien quién puso las órdenes, "
                  "qué cantidad se ejecutó y a qué orden corresponde cada comisión. Para saber "
                  "en qué mercado se ganó una recompensa hará falta una segunda prueba.", y, 10.2, 14) - 12

    sections = [
        ("Qué aporta la revisión de incentivos", [
            "En enero, Polymarket publicó que el porcentaje de las comisiones destinado a los makers "
            "de los mercados cripto de 15 minutos pasó del 100 % al 20 %. La primera ventana duró "
            "de viernes a domingo. Al emparejar los días de la semana queda un fin de semana por regla. "
            "En febrero, multiplicar por el precio la fórmula impresa reproduce los 42 importes en USDC "
            "de las tablas de cripto y deportes. Falta verificar el cargo efectivo. "
            + linked("[1]", "https://web.archive.org/web/20260122073220/https://docs.polymarket.com/developers/market-makers/maker-rebates-program")
            + " " + linked("[2]", "https://web.archive.org/web/20260220174509/https://docs.polymarket.com/trading/fees"),
            "Para el 20 de noviembre a las 23:59 UTC, Polymarket anunció un primer rebate del 3 % "
            "de las comisiones elegibles al alcanzar 200.000 unidades de volumen maker ponderado en "
            "30 días. También cambian las condiciones del taker. Si el tramo se aplica como se anunció, "
            "compararía makers próximos al umbral dentro del mismo mercado. Antes comprobaría que "
            "sus pagos reflejan el salto y que sus propios costes como takers son comparables. "
            + linked("[3]", "https://docs.polymarket.com/programs/fee-and-rebate-changes-november-2026"),
        ]),
        ("Qué estudiaría sobre las recompensas por cotizar", [
            "¿Qué fracción del dinero pagado por cotizar llegó a wallets con al menos una ejecución "
            "pasiva en el mercado y el periodo que generaron la recompensa? Empezaría por los pagos "
            "para incluir también a quienes cobraron sin ejecutar. El contrato patrocinado examinado "
            "registra el mercado al recibir los fondos y solo el destinatario y el importe al repartirlos. "
            "Polymarket documenta un desglose por mercado para la cuenta autenticada. El primer caso "
            "exige conciliar esos apuntes con el pago y verificar la ejecución por separado. "
            + linked("[4]", "https://sourcify.dev/server/v2/contract/137/0xf7cd89be08af4d4d6b1522852ced49fc10169f64?fields=sources,abi")
            + " " + linked("[5]", "https://docs.polymarket.com/api-reference/rewards/get-earnings-for-user-by-date"),
            "También podemos seguir a la wallet después del cobro. Una ejecución posterior puede "
            "proceder de una orden antigua. Si la misma orden ya tuvo una ejecución parcial antes del "
            "pago, esa parte de la actividad posterior se puede reconocer en el historial público.",
        ]),
        ("Decisión pendiente", [
            "Propongo dos consultas de lectura, una para identificar la red de Polygon y otra para "
            "obtener el recibo de una transacción publicada. El artículo "
            "describe una compra de 115,07 participaciones frente a dos órdenes pasivas de 15,07 y 100. "
            "Ese contraste validaría la lectura de una operación. Para el estudio de recompensas "
            "seguiría faltando un pago con su desglose por mercado. Pediría ese dato si los registros "
            "accesibles no permiten reconstruirlo. La consulta del recibo está pendiente de aprobación. "
            + linked("[6]", "https://arxiv.org/html/2610.06412v1"),
        ]),
    ]
    for heading, blocks in sections:
        y = paragraph(pdf, heading, y, 10.6, 14, True) - 4
        for block in blocks:
            y = paragraph(pdf, block, y, 10.2, 14) - 7
        y -= 5
    if y < 53:
        raise ValueError("Text reaches the page footer")
    pdf.setFont("Nota", 8.5)
    pdf.drawString(LEFT, 36, "Fuentes enlazadas en el texto")
    pdf.drawRightString(WIDTH - LEFT, 36, "1 / 1")
    pdf.showPage()
    pdf.save()


if __name__ == "__main__":
    main()

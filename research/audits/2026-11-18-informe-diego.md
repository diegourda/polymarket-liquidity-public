# Incentivos de liquidez en Polymarket International

Revisión documental a 18 de noviembre de 2026. Texto para los coautores.

## Los incentivos de liquidez de Polymarket en 2026

*Revisión para los coautores*

El cambio más reciente se anunció el 16 de noviembre. Polymarket prevé sustituir el 20 de noviembre, a las 23:59 UTC, las bolsas diarias de rebates por mercado por tramos personales. Un maker cobraría entre el 0 % y el 15 % de la comisión que generan sus ejecuciones, según su volumen ponderado en los últimos 30 días. También cambian la tarifa y las devoluciones de algunos takers. La plataforma mantiene las reglas de recompensa por cotizar. Al 18 de noviembre conocemos la regla propuesta. La activación por mercado queda pendiente de comprobar. [4][f4] [14][f14]

### Qué se paga hoy

El taker cruza una orden que ya está en el libro y paga la comisión aplicable. El maker que dejó esa orden puede participar en el reparto diario de las comisiones. Las quote rewards pagan por mantener órdenes elegibles cerca del precio medio. Una orden puede puntuar y retirarse sin que nadie la ejecute. Por eso una transferencia por cotización y un rebate por ejecución responden a preguntas económicas distintas. [9][f9] [10][f10] [13][f13]

### Cómo se llegó aquí

El 5 de enero Polymarket documentó comisión y rebate en cripto de 15 minutos. Entre los días 9 y 11 destinó el 100 % de las comisiones a los makers y entre el 12 y el 18, el 20 %. La documentación ya describía el reparto por mercado el 6 de enero. El 12 de febrero nacieron los mercados cripto de cinco minutos con comisión. El 18 estaba prevista la extensión a los mercados nuevos de baloncesto universitario masculino estadounidense (NCAAB) y de la Serie A italiana. La ampliación de marzo a otros plazos cripto afectaba a contratos de nueva creación. [35][f35] [41][f41] [42][f42] [43][f43] [6][f6] [36][f36]

El 30 de marzo el historial anunció diez categorías con comisión y mantuvo la excepción de geopolítica. Una guía archivada en junio todavía presentaba varias categorías como futuras. El 28 de abril entró en producción CLOB V2 y las órdenes abiertas tuvieron que reponerse. Polymarket anunció además un millón de dólares en recompensas para esa reapertura. En julio subió el coeficiente taker de Deportes de 0,03 a 0,05 y el historial redujo del 25 % al 15 % la fracción destinada a makers. Otra página oficial cita el 20 %. En octubre hubo una tarifa específica para NFL y NCAAF. La fecha de creación y la tabla asignada a cada mercado importan tanto como el día de negociación. [4][f4] [7][f7] [11][f11] [12][f12] [37][f37] [48][f48]

### Qué estudiaría por separado

Enero ofrece la primera pista para investigar si cambió el rebate con la comisión constante. Hay que comprobar la curva cobrada, la ponderación del reparto y una comparación que permita distinguir el cambio del patrón semanal. En julio se movieron ambos parámetros. Para las quote rewards hay campañas fechadas en March Madness, el Mundial y cripto con liquidación por precio medio temporal (TWAP). Coinciden con torneos o cambios de liquidación que también alteran la negociación. Es defendible investigar quién cobró y dónde operó mientras sigue abierta la atribución causal. [4][f4] [8][f8] [9][f9] [21][f21] [42][f42]

## ¿Quién cobra por cotizar y acaba aportando ejecuciones?

*Propuesta de una página*

Propongo seguir cada recompensa desde su devengo hasta el pago y preguntar qué parte del dinero llegó a direcciones que aportaron al menos una ejecución pasiva en ese mismo mercado y periodo. Esa coincidencia tiene una interpretación concreta. Alguien tomó liquidez de la dirección premiada. Para saber cuánto habría costado operar sin el incentivo necesitaríamos un grupo de comparación.

### La medida

Partiría del universo de pagos de quote rewards de los mercados y días incluidos, también cuando el receptor no haya operado. Para cada activo calcularía el importe pagado a direcciones con alguna ejecución pasiva dividido por el total pagado en ese marco. La unidad es dirección de cobro, condición y día de devengo UTC. Una dirección que opera en otro contrato queda fuera del numerador. Añadiría la concentración del dinero en las diez mayores direcciones, el tamaño efectivamente ejecutado y la distinción entre mercados con operaciones de terceros y mercados donde nadie negoció.

### La información que decide si se puede hacer

Polymarket documenta un extracto autenticado con dirección, condición de mercado, día, activo e importe devengado. La actividad de la wallet identifica clases de pago y transacciones. Falta probar que ambos registros se pueden cuadrar, incluso cuando una transferencia liquida varios mercados. El extracto tendría que cubrir todo lo liquidado en ese pago. Con cuentas voluntarias, los resultados describirían a esas cuentas. Wang ya comparó pagos de wallets y actividad maker en BTC. Una nota del 17 de noviembre también compara recompensas y operaciones en 41 wallets. Nuestra aportación dependería de poder atribuir el pago al mercado sin usar su volumen para repartirlo. [17][f17] [19][f19] [21][f21] [44][f44] [45][f45]

### La primera prueba

Con los permisos y los mercados revisados, tomaría las ventanas de quince minutos propuestas para el 27 y el 29 de abril. Manualmente reconstruiría quién suministró la liquidez, el activo de la comisión y qué registros representan dos caras del mismo cruce. A partir de ahí, el entregable sería la pequeña muestra original, el script de limpieza y el balance de campos presentes, ambiguos y ausentes. Esas ventanas prueban si podemos leer un recibo. Para clasificar una dirección sin ejecución necesitamos cubrir toda la vida negociable de la condición dentro de su día de devengo. [27][f27] [28][f28] [29][f29]

### Cuándo merece la pena ampliar

Continuaría si conseguimos conciliar pagos con devengos y sabemos qué parte del dinero queda sin clasificar. Informaría un intervalo que atribuya todo ese importe incierto primero a receptores sin ejecuciones y luego a receptores con ejecuciones. Si solo conseguimos saldos devengados, propondría medir devengos. Si únicamente vemos abonos agregados entre mercados, retiraría la pregunta de atribución directa. El primer acuerdo con Diego es sobre cómo conseguir un extracto autorizado que permita hacer esa prueba.

## Quién pagaba a quién antes del libro actual

*Anexo documental · Origen y medición*

Diego quiere saber desde cuándo se paga por cotizar. En los materiales antiguos, «liquidity mining» cubre dos actividades económicas distintas. En febrero de 2022 los participantes depositaban liquidez en pools de un creador de mercado automatizado. El documento de la época calculaba la participación por bloque. Sus presupuestos iniciales incluían también devoluciones a traders y otras recompensas. El equipo de Polymarket describe ese antecedente ante la gobernanza de UMA y sitúa el lanzamiento de su nuevo libro de órdenes en diciembre de 2022. Tomar febrero como comienzo de la política del libro añadiría meses con una mecánica diferente a la muestra. [1][f1] [34][f34]

### El primer límite de fecha que podemos defender

Una copia del manual CLOB capturada el 3 de enero de 2023 ya explica cómo puntuar las órdenes limitadas que permanecían en el libro. Las épocas duraban una semana. El tiempo de participación figuraba en la fórmula con una potencia de cinco. En marzo, Polymarket publicó un ejemplo con muestreo aleatorio cada minuto, una ponderación que favorecía tamaño y proximidad al punto medio y otra especificación del tiempo activo. La nota añade que se introdujo puntuación para órdenes de un solo lado en la época 56. Estas versiones bastan para situar el programa a principios de 2023, aunque queda abierta la fecha del primer abono bajo el CLOB. La propuesta de 1,25 millones de UMA presentada en marzo era una solicitud de financiación. [1][f1] [2][f2] [40][f40]

La actualización de producto de finales de noviembre de 2023 describe el paso de reclamar las recompensas manualmente a recibirlas de forma automática cada semana en la dirección del participante. Un historial de cobros puede empezar después que el historial de actividad premiada, incluso con una misma wallet. El mismo manual archivado el 23 de julio de 2024 todavía describía pagos semanales y el 4 de agosto ya describía pagos diarios a medianoche UTC. Una copia técnica de junio de 2025 combinaba pagos diarios con 10.080 observaciones en la ecuación. La frecuencia del abono no determina por sí sola qué periodo se remuneró. [3][f3] [51][f51] [52][f52] [53][f53]

### Qué hace elegible una orden en la versión diaria

El mercado fija un tamaño mínimo y una distancia máxima al punto medio ajustado. La puntuación crece con el tamaño y cae de forma cuadrática al acercarse al límite de distancia. El programa combina cotizaciones complementarias de YES y NO y da más peso a la profundidad a ambos lados. En los extremos del intervalo de precios exige presencia en ambos lados. La cuota del proveedor depende también de los demás participantes. La guía describe hasta 1.440 observaciones por día UTC. Entre dos observaciones no se conoce la secuencia de altas, cancelaciones y ejecuciones. Una orden puntuada puede haber ofrecido una oportunidad de ejecución que nadie quiso tomar. [9][f9]

El patrocinio puede añadir dinero al premio nativo. El patrocinador escoge el mercado y el presupuesto, y los proveedores cobran según la regla de puntuación. Para un estudio de 2026 registraría por separado importe nativo y patrocinado, activo y periodo de devengo. Que una dirección financie la bolsa no la convierte en beneficiaria. [20][f20] [45][f45]

## Comisiones y reparto entre enero y abril de 2026

*Anexo documental · Comisión y reparto*

En cripto de 15 minutos, el historial fecha el inicio el 5 de enero. El manual capturado el 6 anunciaba que el 100 % de las comisiones se repartiría en proporción al volumen maker ejecutado en cada mercado. La captura del 22 especifica el 100 % del 9 al 11 de enero y 20 % del 12 al 18. Tenemos evidencia sobre la regla publicada antes del día 9. La primera deducción y el primer pago siguen pendientes de verificación. La categoría «cripto» por sí sola no basta para asignar una tarifa. [35][f35] [41][f41] [42][f42]

### Cómo se repartía la bolsa

El 16 de enero el historial registra una actualización de la documentación sobre el reparto por volumen y por comisión equivalente. Otra captura, del 20 de febrero, sitúa la cuota del 20 % y la ponderación por curva para el producto de 15 minutos desde el 19 de enero. La página capturada el 22 de enero todavía explicaba el reparto por volumen. Dos makers con el mismo volumen pueden entonces cobrar importes distintos si operan a precios diferentes. En febrero el historial presenta el cálculo por mercado como novedad, aunque la captura de enero ya lo describía. Para estudiar el cambio de ponderación habría que fechar su aplicación y comprobar la bolsa efectivamente utilizada. [35][f35] [41][f41] [43][f43]

### Nuevas cohortes

El producto cripto de cinco minutos nació el 12 de febrero con comisión y reparto maker del 20 %. Para el 18 de febrero se anunciaron comisiones en mercados de nueva creación de NCAAB y Serie A y un reparto del 25 %. Una página de ayuda archivada el 26 todavía mencionaba solo cripto de 15 minutos. Para la elegibilidad publicada de las nuevas cohortes dan más detalle la guía por mercado y el historial de febrero. Ninguna de ellas identifica por sí sola el primer bloque que cobró comisión. [5][f5] [6][f6] [35][f35] [43][f43]

La ampliación anunciada para el 6 de marzo abarcaba mercados cripto nuevos, incluidos los de una hora, cuatro horas, diarios y semanales. El anuncio del 30 de marzo incluía cripto, deportes, finanzas, política, economía, cultura, meteorología, tecnología, menciones y otros. Geopolítica quedaba exenta. La guía de junio aún trataba varias de esas ampliaciones como futuras. Mientras falten configuraciones históricas, dejaría sin clasificar los mercados afectados por la discrepancia. [7][f7] [36][f36]

### Un error económico que se puede detectar a mano

En la guía de febrero, para 100 contratos a 0,50, el coeficiente cripto era 0,25 y el exponente, 2. La ecuación impresa da 100 × 0,25 × (0,5 × 0,5)² = 1,5625. La tabla da 0,78 unidades monetarias, un 1,56 % del nominal de 50. Incluir otro factor de precio reproduce la tabla en ese punto. Haría falta contrastar ambas expresiones a otros precios, en compras y en ventas, y averiguar en qué activo se cobró. Reconstruir la comisión de enero a partir de la página actual borraría esta discrepancia. [6][f6] [13][f13] [42][f42]

## Cambios simultáneos entre abril y noviembre de 2026

*Anexo documental · Cambios simultáneos*

El anuncio del 17 de abril programó la migración de CLOB V2. El comunicado del 28 confirmó la entrada en producción, el cambio de contratos y la necesidad de volver a colocar órdenes. Polymarket anunció para la reapertura 500.000 USD en quote rewards durante las dos primeras horas y otros 500.000 durante el resto del día. Se reiniciaron el libro y los incentivos a la vez. Medir un aumento de profundidad el día 28 mezclaría la reposición de órdenes, el incentivo extraordinario y el acceso a los distintos canales de negociación. [36][f36] [48][f48]

### Deportes y cripto durante el verano

Para March Madness, Polymarket había anunciado el 17 de marzo más de dos millones de dólares entre mercados previos al inicio y en directo, con una antigüedad mínima anunciada de 3,5 segundos. En el Mundial, del 11 de junio al 19 de julio, los límites variaban por partido, fase y momento de juego. El 2 de julio se redujo a 0,0025 el incremento mínimo de precio en determinados mercados del Mundial. Ese cambio por sí solo permite introducir órdenes a precios anteriormente imposibles. El 10 de julio también cambiaron los parámetros de Deportes. [4][f4] [8][f8] [33][f33] [36][f36]

Para el rebate deportivo posterior a ese anuncio, el historial y la guía de comisiones del 14 de julio dan 15 %, mientras que el artículo de ayuda fechado el 21 da 20 %. Además coexistían tarifas deportivas de distintas generaciones. Las cifras documentales candidatas son 15 % y 20 % para el esquema nuevo y hasta 25 % si se desconoce el esquema. No constituyen un intervalo estadístico ni pagos observados. NFL y NCAAF tuvieron en octubre un coeficiente promocional de 0,03. Falta verificar el rebate aplicado durante esa promoción. [10][f10] [11][f11] [12][f12] [37][f37]

En agosto, el presupuesto cripto anunciado fue de un millón de dólares para mercados con liquidación por TWAP. Se asignaron 550.000 a cinco minutos, 350.000 a quince minutos y 100.000 a cuatro horas. La ventana de cálculo del precio final cambió de nuevo para los de cinco minutos el 14 de agosto. También cambió el retardo taker en agosto y septiembre. Wang encuentra una interrupción intermedia y describe pagos relacionados hasta el 5 de septiembre en el contexto que estudia. El anuncio de agosto, la última configuración activa y el último abono pueden tener tres fechas diferentes. [4][f4] [9][f9] [21][f21]

### Lo que anuncia noviembre

El anuncio del 16 fija el cambio para el día 20 a las 23:59 UTC. También está prevista, desde el 23, una migración escalonada de mercados nuevos a Protocol V2, que emplearía ExchangeV3. Los mercados CTF ya existentes conservan sus contratos según el plan. Una ventana que cruce ambos anuncios necesita identificar generación, cohorte y activo. El día del calendario es insuficiente. [14][f14] [15][f15]

## ¿Puede estimarse el efecto del rebate por separado?

*Anexo de identificación · Estudio de comisiones*

El coste para el taker es la comisión que acaba pagando. El beneficio esperado para el maker depende también de la probabilidad de que alguien ejecute su orden y de cuánto cobraría si eso ocurre. Usar el importe diario realizado como tratamiento sería circular porque ese importe ya incorpora el volumen que queremos explicar. Para aislar el incentivo maker habría que encontrar variación previa en la regla de reparto manteniendo comparable el coste del taker.

### Tres contrastes que sí merece la pena examinar

Enero ofrece dos márgenes. El 12 cae la parte destinada a makers. Cerca del 19 aparece una ponderación por comisión equivalente con una cuota documentada del 20 %. El segundo contraste puede modificar el incentivo relativo entre ejecuciones cercanas al centro o a los extremos de precio. Los precios, a su vez, responden a noticias y proximidad al vencimiento. Buscaría series recurrentes comparables, fijaría la exposición con datos anteriores y comprobaría el coste taker a igualdad de precio, cantidad y lado. Los días 9 a 11 fueron viernes a domingo. Con una sola semana posterior y sin comparación válida mantendría la conclusión en el terreno descriptivo. [35][f35] [41][f41] [42][f42] [43][f43]

Julio ilustra por qué importa la base del porcentaje. Bajo la misma curva lineal en el coeficiente, a precio 0,50 y con 100 contratos, el importe ilustrativo de comisión pasa de 0,75 a 1,25. Con las cuotas anunciadas, 25 % de 0,75 y 15 % de 1,25 dan ambos 0,1875. Es una cuenta hipotética de la aportación a la bolsa. El cobro individual seguirá dependiendo de los demás makers, las ejecuciones, la tarifa aplicable y el redondeo. El aumento de coste para el taker sí cambia el incentivo a cruzar. En octubre compararía la promoción de NFL/NCAAF con otras ligas solo después de verificar el rebate, la temporada y las condiciones de juego. [4][f4] [10][f10] [12][f12] [13][f13]

Noviembre introduce variación entre participantes dentro de un mercado. Los umbrales maker anunciados son 200.000, un millón, cuatro millones y diez millones de volumen ponderado acumulado en 30 días. Las tasas subirían del 0 % al 3 %, 7 %, 10 % y 15 %. Una wallet puede cambiar de tramo precisamente porque eligió operar más. Antes de explotar un umbral habría que reconstruir el volumen previo, observar anticipación o acumulación en torno al corte y comprobar equilibrio en actividad previa. Cambia también el rebate taker. Ni el anuncio ni cruzar un umbral constituyen por sí mismos un experimento. [14][f14]

### Qué desenlace justificaría hablar de mejor liquidez

Mediría en una muestra con libro válido el coste de comprar o vender una cantidad fija de contratos, contra el punto medio inmediatamente anterior y con comisión en la misma unidad. Publicaría qué fracción de las veces el libro ni siquiera alcanza esa cantidad. Para los contratos nuevos faltan periodos propios previos al nacimiento. Usaría cohortes anteriores de la misma serie a igual edad y tiempo a vencimiento. Si fallan fechas placebo, cambian a la vez los premios o no hay mercados comparables, retiraría la atribución causal. [16][f16] [24][f24] [25][f25]

## La reforma del 20 de noviembre, categoría por categoría

*Anexo documental · Régimen anunciado*

Al 18 de noviembre la guía vigente calcula la comisión taker como número de contratos × coeficiente × precio × (1 − precio), donde el precio se expresa en dólares por contrato. Como referencia, 100 contratos a 0,50 y coeficiente 0,05 generan 1,25 dólares sobre un nominal de 50 dólares. Eso equivale al 2,5 % del nominal. Llamar al coeficiente «comisión del 5 %» induciría a error. Son parámetros de las guías de noviembre. Los datos históricos necesitan la versión de la regla que correspondía a cada mercado. [13][f13] [14][f14] [16][f16]

### Coeficientes publicados y anunciados

Cripto figura hoy con 0,07. Para BTC al alza o a la baja de cinco y quince minutos se anuncia 0,05 y para las restantes categorías cripto, 0,01. Finanzas y tecnología pasarían de 0,04 a 0,05. En política, el coeficiente vigente de 0,04 pasaría a 0,05 para elecciones y a 0,01 para el resto, salvo geopolítica. Economía, cultura y meteorología pasarían de 0,05 a 0,01 y menciones de 0,04 a 0,01. [13][f13] [14][f14]

La guía general mantiene Deportes con 0,05 y la reforma incluye expresamente NFL y fútbol universitario en ese coeficiente. Otros/general y los contratos combinados figuran en 0,05 en ambas tablas. Los combinados tienen regla propia aunque alguna de sus patas sea geopolítica. Geopolítica sigue con 0. Es la comparación de dos tablas generales. Una serie que conserve una tarifa antigua o promocional exige su propio contraste. [12][f12] [13][f13] [14][f14]

### Por qué dos makers podrían cobrar distinto por la misma operación

Con el sistema de bolsa, la cuota de ejecución del participante se calcula dentro de cada mercado. La tarifa general vigente atribuye un 20 % de las comisiones a la bolsa cripto, un 15 % a Deportes según la guía técnica y un 25 % a varias categorías restantes. En el sistema que se anuncia, importa el historial de 30 días del maker. A precio 0,50, cada contrato añade 0,25 unidades de volumen ponderado, con independencia del nominal que usaría un reporte de volumen en dólares. Los combinados y las ejecuciones sin comisión quedan fuera del rebate maker. [10][f10] [13][f13] [14][f14]

En el lado taker también se eliminarían los niveles Bronze y Silver, los multiplicadores por categoría y los bonos puntuales de ascenso. Para volumen ponderado inferior a 200.000, el rebate taker anunciado sería cero. A partir de ahí las tasas anunciadas son 10 %, 25 %, 40 %, 50 % y 60 %. Para estudiar incidencia económica conviene registrar comisión bruta, rebate maker y rebate taker como conceptos distintos. Una misma dirección puede actuar unas veces como maker y otras como taker. [14][f14]

Para fechar exposición real necesitaríamos la configuración efectiva del contrato y del participante, y un primer recibo compatible por cohorte. La reforma y la migración de protocolo de la semana siguiente tienen calendarios distintos. El corte de esta revisión precede a ambos. [14][f14] [15][f15]

## Qué han medido ya otros investigadores

*Anexo de literatura · Solapamiento con el paper*

El antecedente más próximo para las wallets es Wang (2026). Identifica 16.128 direcciones que negociaron los contratos BTC de cinco minutos del 7 al 31 de agosto. Esas direcciones recibieron 324.000 dólares de recompensas entre todos los mercados. Para atribuir 160.000 al contrato estudiado, pondera los pagos según la fracción de volumen maker negociada allí por cada dirección. Las direcciones que nunca negociaron BTC quedan fuera de esa población. El 71 % que el trabajo atribuye a wallets clasificadas como makers responde a una pregunta distinta de cuánto se pagó por cotizar en la condición y el día donde hubo ejecución. [21][f21]

### Qué aporta la evidencia más reciente

Una nota de Polytrading del 17 de noviembre compara recompensas y resultado de negociación en 41 wallets. Reporta pérdidas en las operaciones de 37. Sus autores declaran que no conservaron el periodo de seguimiento, el método exacto de atribución ni la regla de selección. Sirve como antecedente para la rentabilidad del proveedor. Sus datos publicados no permiten reconstruir el denominador de las recompensas de un mercado. OrcaLayer, por su parte, publica reglas para clasificar proveedores y makers a partir de pagos, frecuencia y volumen pasivo. Una clasificación persistente de la wallet puede coincidir aunque el pago y la operación pertenezcan a mercados diferentes. [44][f44] [26][f26]

Singh recoge transferencias de un distribuidor entre noviembre de 2023 y julio de 2025 y describe expresamente la dificultad de asignarlas a mercados. Prakash observa la retirada de configuraciones de recompensas en determinadas series BTC en 2025. Una configuración permite preguntar cuándo dejó de ofrecerse una bolsa. Para identificar a quién se pagó hacen falta datos de liquidación y desglose. [23][f23] [50][f50]

### Qué exige un estudio de calidad de mercado

Qin y Yang ya examinan la introducción de comisiones en Polymarket con un panel de mercado y mes. En la sección 5 encuentran evidencia de tendencias previas en medidas de toxicidad del flujo y de iliquidez. Una nueva regresión antes/después por categoría tendría poco que añadir y heredaría el problema de comparabilidad. El resultado que nos interesa exige reconstruir el precio al que podía operarse después de comisiones y cuántos contratos había a ese precio. Dubach documenta por qué atribuir bien las ejecuciones y observar la vida de una orden son problemas de medición diferentes. [22][f22] [25][f25]

En la Bolsa de Toronto, Malinova y Park compararon valores sujetos a cambios en el reparto de comisiones. El spread cotizado podía estrecharse sin una reducción estadísticamente clara del coste efectivo con comisiones en su submuestra con tarifa total estable. Para Polymarket conservaría ambas medidas y explicaría qué parte del cambio procede del precio y cuál del cobro explícito. La evidencia revisada justifica probar una atribución directa por mercado. No establece que el método sea inédito ni que los datos permitan llevarlo a cabo. [24][f24]

## Cómo conciliar un devengo con dinero pagado

*Anexo de medición · Estudio de wallets*

El punto de partida es una dirección a la que el programa reconoce ganancias por cotizar. El extracto por día incluye condition_id, maker_address, asset_address e importe. Requiere autenticación y devuelve resultados paginados. El historial de actividad distingue recompensas, rebates maker y rebates taker. En el ejemplo de REWARD se ve una wallet, una transacción, una hora y un importe. La condición de un trade que aparece en otra fila del mismo historial no puede trasladarse al pago. [17][f17] [19][f19]

### Conciliación de una cuenta

Para cada cuenta y activo reuniría el desglose de todos los mercados que entran en la liquidación. Verificaría qué día se ganó el importe y cuándo se pagó, con la zona horaria y el identificador de transacción originales. La guía describe pagos hacia medianoche UTC por el día anterior. Los devengos diarios inferiores al mínimo de un dólar no se pagan ni se arrastran. Aplicar ese filtro a cada fila de mercado antes de sumar podría eliminar componentes válidos de un abono. Si hay una diferencia, guardaría el saldo y comprobaría umbral, desfase, redondeo y posibles abonos parciales. Un importe compatible con varias explicaciones conserva el estado indeterminado. [17][f17] [18][f18] [45][f45]

En la documentación de la ruta por mercado, sponsored=true significa ganancias solo patrocinadas. En la ruta de totales, la guía indica que con ese mismo ajuste el total incluye ganancias nativas y patrocinadas, con desglose opcional. Registraría ruta, versión, parámetro y activo antes de sumar. Las tablas de rebates maker tienen condición y día, pero devolverían por construcción a participantes con ejecuciones. Usarlas para identificar quote rewards sesgaría el resultado hacia una coincidencia alta. [9][f9] [10][f10] [17][f17] [45][f45]

La interfaz publicada de un distribuidor ilustra qué se pierde al pasar de un abono al mercado. El evento Sponsored lleva identificador del mercado financiado, patrocinador e intervalo. DistributedRewards lleva destinatario e importe. El contrato documenta el movimiento de entrada del patrocinador y el de salida al proveedor con campos distintos. No se ha verificado que ese emisor cubra el programa nativo o las fechas del piloto. [20][f20] [49][f49]

### Ejemplo ilustrativo

Una cuenta devenga 0,80 en un mercado y 0,70 en otro, en el mismo activo y ciclo. Si el extracto completo y el abono identificado del programa cuadran en 1,50, una ejecución pasiva en el primer mercado clasifica 0,80 con ejecución. Los 0,70 restantes solo se pueden clasificar como «sin ejecución» tras cubrir todo el intervalo del segundo mercado. Si solo viéramos la transferencia de 1,50 y dos operaciones, desconoceríamos qué importe corresponde a cada condición. Es un ejemplo de construcción de la medida.

Si cobra una dirección proxy y otra firma las órdenes, necesitaríamos un vínculo documentado y válido en ese periodo. La unidad propuesta es la dirección económica trazable. Una agrupación de direcciones por similitud de comportamiento introduciría identidades imposibles de auditar. [17][f17] [19][f19]

## Qué pueden demostrar los primeros recibos de Polygon

*Anexo técnico · Piloto pendiente de aprobación*

El alcance propuesto toma el primer intervalo activo de hasta quince minutos de un mercado ya seleccionado el 27 y el 29 de abril y excluye el día de la migración. La idea es comprobar dos generaciones del exchange. La fecha orienta la búsqueda. El emisor, el código desplegado y la interfaz aplicable deciden qué versión se está leyendo. Se escogerían en orden de bloque y transacción hasta dos recibos completos por versión. Seleccionar solo operaciones con comisión positiva impediría comprobar las comisiones cero. [27][f27] [28][f28] [30][f30]

### Del registro al mercado

En V1, OrderFilled contiene hash de orden, maker, taker, identificadores de activo ofrecido y recibido, cantidades y fee. En V2 figuran también lado y tokenId en una interfaz diferente. El nombre del mercado y el identificador de su condición exigen una correspondencia externa revisada con los tokens de resultado. La cabecera de bloque aporta la hora de liquidación en cadena. La hora exacta del cruce fuera de cadena requiere otra fuente. Conservaría bloque y su hash, transacción, índice de log y emisor, además de cantidades enteras, activo y decimales. [16][f16] [38][f38] [39][f39]

En la ruta matchOrders, cada pierna pasiva tiene un OrderFilled. El contrato emite otro OrderFilled para la orden agresiva y un OrdersMatched con ese hash. En el registro agregado, el campo maker puede contener al agresor y el campo taker al propio exchange. Marcar todos los campos maker como proveedores crearía una ejecución pasiva ficticia y duplicaría volumen. Reconciliaría las piernas por orden, ruta y transacción. Si la transacción agrupa cruces o usa otra ruta, la interpretación puede cambiar. También evitaría contar YES y NO como liquidez independiente cuando representan el mismo cruce económico. [27][f27] [28][f28] [38][f38] [39][f39]

### Qué significa el campo de comisión

Una ruta de V1 permite ejecutar en el exchange y devolver después el exceso de comisión. Cuando procede, FeeRefunded relaciona devolución, activo, titular y comisión finalmente cargada a la orden. Guardaría comisión bruta, devolución inmediata e importe neto con sus unidades. El rebate diario del programa se liquida por otro mecanismo. En una prueba publicada de V1 una compra de 100 YES a 0,40 contra dos ventas pasivas de la misma dirección genera dos piernas y una sola dirección proveedora. La comisión neta del comprador está expresada en YES y las de las ventas están expresadas en colateral. En la prueba de V2 aparecen cobros en colateral. Estas cifras provienen de pruebas del código. [29][f29] [46][f46] [47][f47]

### Qué recibiría Diego

La entrega posterior incluiría las respuestas originales con SHA-256, la tabla limpia con la referencia a cada log, el script reproducible y un informe con duplicados, cobertura y campos irresolubles. Los límites propuestos para ejecuciones son 12 intentos y 4 MiB, incluidos reintentos, con coste cero. Si la ventana queda truncada, se registra como incompleta. El ejemplo autenticado y el código del contrato demuestran que existen campos candidatos. Siguen pendientes los identificadores de mercado revisados, los derechos sobre la ruta y el permiso para ejecutar el alcance final.

## Cómo interpretar una coincidencia y una ausencia

*Anexo de diseño · Criterios para continuar*

Para cada unidad pagada, la ejecución debe pertenecer a la misma dirección económica, condición y parte activa del día de devengo. Un solo cruce da un indicador positivo. Una ejecución de un contrato y cien ejecuciones de gran tamaño valen lo mismo para ese indicador. Por eso informaría por separado el volumen pasivo y la proporción del volumen pasivo del mercado ejecutada por receptores. Presentaría resultados ponderados por dinero y por número de unidades receptoras. Eliminar temporalmente la mayor dirección revela si el indicador agregado depende de ella. [17][f17] [21][f21] [27][f27] [28][f28]

### El tratamiento de los ceros

En los mercados con cobertura completa distinguiría si ejecutó la dirección premiada, si solo ejecutaron otros makers o si nadie negoció durante el periodo. Solo la segunda revela que hubo demanda satisfecha por otras direcciones. Incluso en ese caso quizá el receptor ofreció el otro lado del libro o un precio distinto. En contratos de cinco minutos el día de devengo incluye solo la parte de esos cinco minutos en la que se pudo negociar. Un placebo que desplace el día dentro de la misma condición generaría ceros mecánicos. Compararía condiciones simultáneas de igual serie con actividad previa comparable, y solo usaría días desplazados en mercados que siguieran abiertos.

### Incertidumbre por pagos no clasificables

Para un activo y un marco con total pagado conocido T > 0, sea C el importe con ejecución confirmada y U el importe del marco cuya coincidencia sigue indeterminada. La fracción compatible con los registros va desde C/T hasta (C + U)/T. Si de 100 unidades pagadas hay 38 con ejecución probada, 42 sin ejecución con cobertura completa y 20 indeterminadas, el intervalo es del 38 % al 58 %. Es un ejemplo, no un resultado del piloto. La anchura, U/T, indica exactamente cuánta incertidumbre elimina conseguir mejores enlaces. Si desconocemos T, un porcentaje de las filas accesibles describe solo esas filas. Con T igual a cero el porcentaje carece de definición.

Una muestra voluntaria puede servir para validar el mecanismo contable. Las direcciones que deciden colaborar pueden ser las mayores o las más activas. La cobertura y el peso de esas direcciones deben acompañar cualquier resultado. Si más adelante se dispone de muchos mercados y días, estudiaría la incertidumbre por mercado o evento y por periodos compartidos. Esa incertidumbre de muestreo se presenta aparte del intervalo debido a datos sin identificar.

### Decisión que queda abierta

La fase 1 sigue abierta. El proyecto tiene una revisión documental de otra instancia de IA con correcciones pendientes de resolver por los coautores. Antes de acceder a datos se debe documentar el permiso aplicable al equipo, al proveedor y al uso previsto, incluida la replicación. El plan de fase 2 fue aprobado como propuesta. Con ese alcance se podrá comprobar una coincidencia positiva y revisar comisiones a mano. Medir costes ejecutables a un tamaño fijo exigiría además profundidad histórica válida. La cobertura publicada por un archivo de libros es una pista documental pendiente de comprobación para los mercados concretos. [25][f25] [31][f31] [32][f32]

## Procedencia de la evidencia y cuestiones abiertas

*Nota de fuentes*

La revisión abarca el libro internacional de Polymarket y sus reglas publicadas hasta el 18 de noviembre de 2026. Las fechas de anuncios se conservan aunque las páginas estuvieran editadas después. Una captura anterior y otra posterior permiten acotar cuándo cambió un texto. Para fechar la primera aplicación en producción habría que identificar un mercado elegible y un registro técnico compatible. Los ejemplos numéricos son cuentas sobre reglas publicadas o casos ilustrativos. Ninguna cifra procede de un nuevo muestreo de operaciones.

### Capturas que cambian la interpretación

El manual del 6 de enero de 2026 y el del 22 permiten comparar la regla publicada antes y después del cambio de reparto. La captura de febrero que distingue 5 y 15 minutos, NCAAB y Serie A acota la cobertura por producto. Se verificó el contenido de estas versiones conservadas en Internet Archive. Sus huellas SHA-256 se registran en la auditoría del proyecto. La entrada de julio sobre las tarifas deportivas ya figuraba en una captura del 10 de agosto de la URL a la que se redirigió el historial. Citar el estado actual de una web como única evidencia puede desplazar artificialmente la fecha de una regla. [33][f33] [41][f41] [42][f42] [43][f43]

### Cuestiones que cambian la respuesta

Si el contrato no tiene una configuración histórica trazable, su fecha de tratamiento queda desconocida. Si los recibos solo permiten reconstruir una dirección agregada o si no se identifica el activo de una devolución, quedan desconocidos el rol o la comisión neta. Si hay pagos sin condición y tampoco se consigue el desglose del devengo, la hipótesis sobre quién cobró en ese mercado sigue sin poder medirse. El importe que falta debe figurar en el resultado junto al importe conciliado.

La literatura se contrastó con originales sobre las comisiones de Polymarket, el reparto de recompensas por dirección y la medición del coste de ejecución. La nota del 17 de noviembre se trata como investigación de sus autores con una muestra de conveniencia. No se replicaron los microdatos de esos estudios. Las implementaciones y pruebas oficiales del exchange se leyeron en revisiones concretas del repositorio. Un emisor que ejecutara otro código exigiría una interpretación nueva. [21][f21] [22][f22] [23][f23] [24][f24] [25][f25] [27][f27] [28][f28] [44][f44] [46][f46] [47][f47]

### Alcance de las dos fases

El plan del proyecto encarga a la primera fase documentar las reglas, contrastar la literatura y resolver las discrepancias institucionales. La segunda fase pregunta si pueden verificarse los datos a ambos lados del cambio de abril y si un pago puede enlazarse con una ejecución pasiva. No fija 2022 como periodo de estudio. El antecedente de aquel año sirve únicamente para identificar cuándo cambió el objeto económico. La decisión de ampliar el piloto dependerá de qué campos se puedan reconstruir y de si los coautores disponen de una vía documentada para acceder a ellos.

## Referencias documentales

[f1]: https://discourse.uma.xyz/t/funding-request-polymarket-clob-liquidity-mining-program/1943 "Polymarket ante UMA, 16 de marzo de 2023"
[f2]: https://paragraph.com/@polymarket/an-in-depth-overview-of-polymarket-s-market-making-rewards-program "Polymarket, reglas del libro en marzo de 2023"
[f3]: https://paragraph.com/@polymarket/11-27-12-1-product-update "Polymarket, paso al pago automático semanal"
[f4]: https://docs.polymarket.com/changelog/predictions "Polymarket, historial de cambios"
[f5]: https://web.archive.org/web/20260226043000/https://help.polymarket.com/en/articles/13364471-maker-rebates-program "Programa maker, archivo de febrero de 2026"
[f6]: https://web.archive.org/web/20260220174509/https://docs.polymarket.com/trading/fees "Comisiones, archivo del 20 de febrero"
[f7]: https://web.archive.org/web/20260610165840/https://help.polymarket.com/en/articles/13364478-trading-fees "Centro de ayuda, archivo del 10 de junio"
[f8]: https://web.archive.org/web/20260613094021/https://docs.polymarket.com/market-makers/liquidity-rewards "Recompensas del Mundial, archivo del 13 de junio"
[f9]: https://docs.polymarket.com/programs/liquidity-rewards "Polymarket, puntuación de órdenes y campaña TWAP"
[f10]: https://docs.polymarket.com/programs/maker-rebates "Polymarket, cuota maker y regla de reparto"
[f11]: https://help.polymarket.com/en/articles/13364471-maker-rebates-program "Centro de ayuda, reparto deportivo del 20 %"
[f12]: https://polymarket.com/fees "Polymarket, tablas deportivas y promoción de octubre"
[f13]: https://docs.polymarket.com/trading/fees "Polymarket, tarifas y unidades"
[f14]: https://docs.polymarket.com/programs/fee-and-rebate-changes-november-2026 "Polymarket, reforma anunciada para noviembre"
[f15]: https://docs.polymarket.com/migrate/polymarket-v2/overview "Polymarket, calendario previsto de Protocol V2"
[f16]: https://docs.polymarket.com/market-data/market-details "Polymarket, campos de mercado y de calendario"
[f17]: https://docs.polymarket.com/api-reference/rewards/get-earnings-for-user-by-date "Polymarket, devengos por usuario y fecha"
[f18]: https://help.polymarket.com/en/articles/13364466-liquidity-rewards "Polymarket, umbral diario de las quote rewards"
[f19]: https://docs.polymarket.com/trading/wallet-activity "Polymarket, actividad y clases de pago"
[f20]: https://help.polymarket.com/en/articles/13755867-sponsor-market-rewards "Polymarket, patrocinio de mercados"
[f21]: https://www.guangzhe-wang.com/assets/papers/twap-settlement-manipulation.pdf "Wang, Economics Letters (2026), p. 4"
[f22]: https://arxiv.org/html/2606.04217v2 "Qin y Yang, base Polymarket-v1, § 5"
[f23]: https://www.cs.cit.tum.de/fileadmin/w00cfj/sebis/_my_direct_uploads/20250903_Parshant_MA_Thesis.pdf "Singh, tesis de la TUM, § 4.3.2"
[f24]: https://www.cbs.dk/files/cbs.dk/katyamalinovapaper_0.pdf "Malinova y Park, estudio de la Bolsa de Toronto"
[f25]: https://arxiv.org/html/2605.11640v1 "Dubach, medición de ejecuciones y libros"
[f26]: https://orcalayer.com/methodology "OrcaLayer, criterios de clasificación de wallets"
[f27]: https://github.com/Polymarket/ctf-exchange/blob/80cbf37d464c652ba21aa93b73804cbded4952ac/src/exchange/mixins/Trading.sol#L126-L170 "Polymarket, emparejamiento de órdenes en V1"
[f28]: https://github.com/Polymarket/ctf-exchange-v2/blob/ccc0596074f4dfd62c944fbca4de252893b82b4b/src/exchange/mixins/Trading.sol#L240-L296 "Polymarket, emparejamiento de órdenes en V2"
[f29]: https://github.com/Polymarket/exchange-fee-module/blob/1a3c31c48275a9adceb039a05cfcf15aba4629bc/src/FeeModule.sol#L42-L58 "Polymarket, reembolso de exceso en el módulo V1"
[f30]: https://docs.polymarket.com/resources/contracts "Polymarket, contratos y activos"
[f31]: https://polymarket.com/tos "Polymarket, términos de uso del 11 de agosto"
[f32]: https://pmdata.dev/docs/historical-data-details/polymarket "PMData, cobertura histórica declarada"
[f33]: https://web.archive.org/web/20260810171411/https://docs.polymarket.com/changelog/predictions "Polymarket, historial archivado en agosto"
[f34]: https://web.archive.org/web/20220218015439/https://docs.polymarket.com/liquidity-mining-and-trading-rewards "Polymarket, programa de pools en febrero de 2022"
[f35]: https://web.archive.org/web/20260220045929/https://docs.polymarket.com/changelog "Polymarket, historial archivado en febrero"
[f36]: https://web.archive.org/web/20260515172252/https://docs.polymarket.com/changelog "Polymarket, historial archivado en mayo"
[f37]: https://web.archive.org/web/20260714203927/https://help.polymarket.com/en/articles/13364478-trading-fees "Polymarket, guía de comisiones del 14 de julio"
[f38]: https://github.com/Polymarket/ctf-exchange/blob/ed5c7708b7be3aa98bf5f0c6602b57cc498e2ef4/src/exchange/interfaces/ITrading.sol "Interfaz V1 del evento OrderFilled"
[f39]: https://github.com/Polymarket/ctf-exchange-v2/blob/ccc0596074f4dfd62c944fbca4de252893b82b4b/src/exchange/interfaces/ITrading.sol "Interfaz V2 del evento OrderFilled"
[f40]: https://web.archive.org/web/20230103205813/https://polymarket.github.io/slate-docs/ "Manual CLOB archivado el 3 de enero de 2023"
[f41]: https://web.archive.org/web/20260106022033/https://docs.polymarket.com/developers/market-makers/maker-rebates-program "Reparto documentado el 6 de enero de 2026"
[f42]: https://web.archive.org/web/20260122073220/https://docs.polymarket.com/developers/market-makers/maker-rebates-program "Calendario capturado el 22 de enero"
[f43]: https://web.archive.org/web/20260220115335/https://docs.polymarket.com/market-makers/maker-rebates "Ponderación y cohortes en la captura del 20 de febrero"
[f44]: https://polytrading.app/research/liquidity-rewards-vs-fill-losses "Polytrading, nota del 17 de noviembre"
[f45]: https://docs.polymarket.com/api-reference/rewards/get-total-earnings-for-user-by-date "Polymarket, ganancias agregadas de la cuenta"
[f46]: https://github.com/Polymarket/exchange-fee-module/blob/1a3c31c48275a9adceb039a05cfcf15aba4629bc/src/test/FeeModule.t.sol#L18-L95 "Ejemplo de prueba del módulo V1"
[f47]: https://github.com/Polymarket/ctf-exchange-v2/blob/ccc0596074f4dfd62c944fbca4de252893b82b4b/src/test/MatchOrders.t.sol#L128-L166 "Ejemplo de prueba del exchange V2"
[f48]: https://x.com/Polymarket/status/2049097914669052257 "Polymarket, anuncio de la reapertura del 28 de abril"
[f49]: https://polygonscan.com/address/0xf7cd89be08af4d4d6b1522852ced49fc10169f64#code "Interfaz publicada de un distribuidor de recompensas"
[f50]: https://shivesh777.github.io/assets/pdf/longshot_prediction_market.pdf "Prakash, contratos de BTC y configuración de premios, § 8.2"
[f51]: https://web.archive.org/web/20240723124046/https://docs.polymarket.com/ "Manual con pago semanal, 23 de julio de 2024"
[f52]: https://web.archive.org/web/20240804175738/https://docs.polymarket.com/ "Manual con pago diario, 4 de agosto de 2024"
[f53]: https://web.archive.org/web/20250615113248/https://docs.polymarket.com/developers/rewards/overview "Metodología archivada en junio de 2025"

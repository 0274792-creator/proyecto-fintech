# MarketLens — MVP local

Panel web local para consultar historial de mercado y exportar los resultados seleccionados a CSV.

## Ejecutar

1. Abre una terminal en la carpeta `market_data_exports`.
2. Instala las dependencias de `requirements.txt` si aún no están disponibles.
3. Ejecuta `python app.py`.
4. Abre `http://127.0.0.1:8000` en el navegador.

El panel consulta Yahoo Finance mediante `yfinance`. El menú abre seis secciones independientes: Inicio, Explorar, Mi análisis, Gráficas, Datos históricos y Planes. Cambiar de sección conserva filtros y resultados; el hash de URL permite volver con los controles del navegador. La consulta termina en Mi análisis. La sección Gráficas presenta tanto una línea interactiva de cierres (con comparación en base 100 solo para fechas coincidentes) como velas OHLC y volumen. Escenarios muestran la mediana real (cuantil 0.50 de `numpy.quantile`) y la banda de percentiles 5–95. El CSV descarga todas las filas; la tabla de pantalla enseña las más recientes.

El logo original está incluido como `marketlens-orbital-logo.png` y se sirve localmente en la portada y en la cabecera.

Para probar el selector de planes sin pagos, inicia el servidor local con `MARKETLENS_DEMO=true` en el entorno. En Windows PowerShell, establece `$env:MARKETLENS_DEMO='true'` y luego ejecuta `python app.py`. En el selector de la barra superior podrás alternar Gratis, Básico, Intermedio y Avanzado. El selector solo cambia la presentación: no modifica las suscripciones ni el estado de pago; las exportaciones durante demo tampoco consumen la cuota real.

## Planes y métricas

- Gratis: 5 descargas CSV por mes.
- Básico: $249 MXN/mes, hasta 20 descargas.
- Intermedio: $499 MXN/mes, hasta 100 descargas.
- Avanzado: $999 MXN/mes, descargas ilimitadas.

Estos importes, cuotas y nombres son una propuesta de producto elegida para el prototipo; no están validados todavía con clientes ni sustituyen el modelo financiero aprobado de ARPU de MXN 600/mes. Confirma la tabla antes de anunciarla o cobrarla.

El plan Gratis permite consultas históricas y velas OHLC. Básico desbloquea rendimiento acumulado y anualizado. Intermedio desbloquea el panel de métricas de riesgo, figuras técnicas y escenarios basados en ventanas históricas (21, 63 y 252 sesiones, si hay observaciones suficientes). Avanzado hereda esas funciones e incluye exportaciones ilimitadas. Las consultas de datos no cuentan como descargas; solo cuenta cada CSV generado correctamente. El periodo se reinicia por mes UTC. Los precios, límites y separación de funciones por plan son una propuesta pendiente de aprobación comercial.

La gráfica de velas y las figuras son herramientas descriptivas: la detección de patrones es aproximada y puede producir falsos positivos. Los escenarios muestran cuantiles empíricos de ventanas históricas solapadas; no son pronósticos, probabilidades futuras ni recomendaciones de inversión. No se incluyen comisiones, impuestos ni cambios de régimen de mercado.

## Cuentas y planes

El botón «Iniciar sesión» de la barra superior abre el portal de cuenta: crea una cuenta con usuario y contraseña o inicia sesión. Las contraseñas se guardan solo como hash PBKDF2-SHA256 con sal; la sesión dura 30 días en una cookie HttpOnly y, tras 5 intentos fallidos, ese usuario queda bloqueado 15 minutos. Tu plan y tu cuota de descargas pertenecen a la cuenta, así que te siguen en cualquier navegador; al crear la cuenta se conservan las descargas que ya usaste como visitante, y al cerrar sesión el navegador vuelve al plan Gratis.

Los botones de los planes piden iniciar sesión y luego:

- Con Mercado Pago configurado, abren el checkout real.
- Sin Mercado Pago y con el servidor en esta computadora (`127.0.0.1`), usan un **pago simulado**: una ventana confirma el plan y el precio y lo activa sin tarjeta ni cobro. Puedes cambiar de plan o volver a Gratis. Para permitirlo en otro host, define `MARKETLENS_SIMULATED_CHECKOUT=true`; nunca se usa si Mercado Pago está configurado.

### Perfil de prueba del plan Avanzado

Para demostraciones, `python create_trial_account.py` (desde esta carpeta, con el Python de `../.venv`) crea o restablece la cuenta `prueba.avanzado` en el plan Avanzado con un pago simulado y muestra una contraseña aleatoria una sola vez. Usa `--username` y `--password` para elegir otros datos.

## Beta privada con enlace

Desde la raíz del proyecto, `./start_beta.sh` publica la app en una dirección HTTPS gratuita `*.trycloudflare.com` (túnel rápido de Cloudflare, sin cuenta ni puertos abiertos) y muestra un enlace de invitación. Sin ese enlace la app es invisible: el servidor no responde nada y cierra la conexión, así que la dirección parece apagada (el webhook de pagos solo queda accesible si Mercado Pago está configurado). La beta solo está en línea mientras el script corre en esta computadora, y la dirección cambia cada vez que inicia. El código de invitación se conserva entre reinicios; `INVITE=tu-codigo-secreto ./start_beta.sh` lo elige a mano (16+ caracteres) y `NEW_INVITE=1 ./start_beta.sh` genera uno nuevo e invalida los enlaces anteriores. Requiere `.venv` y el binario `cloudflared` en `.tools/` (el script indica cómo obtenerlos).

## Beta en línea 24/7 (Render, plan gratuito)

`render.yaml` (en la raíz) despliega la beta en Render sin depender de esta computadora. En Render: **New → Blueprint**, elige este repositorio y escribe los dos secretos que pide: `MARKETLENS_BETA_TOKEN` (código de invitación, 16+ caracteres) y `MARKETLENS_TRIAL_PASSWORD` (contraseña del perfil `prueba.avanzado`). El enlace para compartir es `https://<servicio>.onrender.com/?invite=<código>`; sin él la app no responde. Si falta el código, el servidor se niega a arrancar.

Límites del plan gratuito: el servicio se duerme tras 15 minutos sin visitas (la siguiente visita tarda ~1 minuto) y el disco se reinicia al dormir o redesplegar, así que las cuentas creadas por visitantes se borran; el perfil de prueba se vuelve a crear en cada arranque. Los planes usan el pago simulado, sin cobros.

## Informe comparativo

El informe (`/informe`) compara 2 o 3 activos en sus fechas de cotización comunes, con base 100. Está disponible en todos los planes con los mismos permisos que el panel: Gratis ve la gráfica; Básico agrega rendimiento acumulado y CAGR; Intermedio/Avanzado agregan volatilidad, caída máxima y Sharpe. Cada activo muestra su moneda de cotización y, si las monedas son distintas (por ejemplo MXN y USD), el informe lo advierte porque no se aplica conversión cambiaria.

## Panel completo de métricas
El panel Intermedio/Avanzado incluye rendimiento acumulado, CAGR, volatilidad anualizada, Sharpe, Sortino, drawdown máximo/duración, Beta y alfa frente al S&P 500, VaR/CVaR históricos a un día, porcentaje de días positivos y los mejores/peores días. Beta/alfa necesitan al menos 30 retornos diarios coincidentes; de faltar el benchmark o el historial, se muestra N/D. También se omiten si el activo cotiza en una moneda distinta a la del S&P 500 (USD). Para Beta y alfa se compara internamente con S&P 500 aunque no se seleccione como activo, sin añadirlo a las filas/CSV solicitados.

Supuestos visibles en la interfaz: 252 sesiones anuales, tasa libre de riesgo de 0% para Sharpe/Sortino/alfa, rendimientos de precios ajustados si están disponibles y VaR/CVaR por cuantiles históricos. Los escenarios de varios horizontes siguen usando ventanas solapadas. Ninguna de estas medidas tiene ajuste por inflación, impuestos o comisiones y ninguna es asesoría de inversión.

La aplicación registra un identificador anónimo del navegador y el uso mensual en SQLite. El checkout mensual recurrente está preparado con suscripciones de Mercado Pago, pero permanece inactivo hasta configurar credenciales. El estado de la suscripción solo cambia cuando llega un webhook firmado de Mercado Pago; la URL de regreso del checkout nunca activa un plan, solo muestra el estado ya registrado. Si ningún webhook confirma un checkout en 1 hora, se marca como vencido y el visitante puede iniciar otro. No hay costo por usar webhooks; Mercado Pago solo cobra su comisión sobre pagos exitosos. Para habilitarlo en un despliegue, define `MP_ACCESS_TOKEN`, `MP_WEBHOOK_SECRET` y `MARKETLENS_PUBLIC_URL` (URL pública HTTPS) en el entorno privado del servidor; configura el webhook de Mercado Pago hacia `/api/billing/webhook`. Nunca guardes tokens en el repositorio. El cliente debe aceptar el importe y autorizar explícitamente el plan en el checkout de Mercado Pago. Sin credenciales, los botones de suscripción permanecen deshabilitados y no se realizan cobros.

Antes de cobrar a clientes reales faltan autenticación de cuentas, HTTPS y despliegue público, flujo de cancelación/gestión de suscripción y pruebas end-to-end con credenciales sandbox de Mercado Pago. El contador anónimo del navegador sirve para el prototipo local; no es una protección suficiente contra eludir cuotas en producción.

## Probar

Desde esta carpeta, ejecuta `python -m unittest discover -v`. Las pruebas usan datos sintéticos y una base temporal; no envían solicitudes de pago.

## Límites

- Yahoo Finance puede retrasar, modificar o limitar la disponibilidad de sus datos; no es una fuente oficial de precios en tiempo real ni tiene licencia para redistribución comercial. Las consultas se guardan en memoria 15 minutos para no repetir descargas.
- Solo las descargas CSV cuentan para la cuota; la tabla en pantalla no se mide.
- La app es local y experimental: tiene cuentas con usuario y contraseña, pero sin verificación de correo ni recuperación de contraseña; no incluye alojamiento de producción, custodia, asesoría ni ejecución de inversiones.
- El CSV descargado incluye las columnas de precio/volumen disponibles, fecha, activo, ticker y moneda.

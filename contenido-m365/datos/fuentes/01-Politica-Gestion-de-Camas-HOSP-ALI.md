<!-- header: Hospital HOSP-ALI (ficticio) · Unidad de Gestión de Camas · DOCUMENTO SINTÉTICO -->
# Política de gestión de camas del Hospital HOSP-ALI

**Código:** PGC-01 · **Versión:** 3.2 · **Aprobada por:** Comisión de Dirección · **Vigencia:** desde el 1 de octubre de 2026

*DOCUMENTO SINTÉTICO para la demo de Copilot Studio y SAS Viya. Hospital, personas y cifras ficticios. No es una política real de ningún servicio de salud.*

## 1. Objeto y alcance

Esta política regula la asignación de camas de hospitalización del Hospital HOSP-ALI y la respuesta ante una ocupación elevada. Se aplica a los servicios de Medicina Interna, Cirugía General, Traumatología y UCI, a Urgencias, a Admisión y a la Unidad de Gestión de Camas (UGC).

## 2. Principios

- **El paciente en el lugar adecuado:** cada paciente ingresa, siempre que sea posible, en una cama de su servicio.
- **Anticipación:** las decisiones se toman con la previsión de ocupación a 7 días, no solo con el censo del día.
- **Decisión clínica:** las altas son siempre decisión del médico responsable. Los objetivos de altas de esta política son de planificación y nunca sustituyen el criterio clínico.
- **Trazabilidad:** toda activación de medidas de contingencia queda registrada en el acta de la reunión de camas o del Comité de Contingencia.

## 3. Definiciones

| Término | Definición |
|---|---|
| Camas operativas | Camas en servicio con personal asignado. Son el denominador de la ocupación; no incluyen camas cerradas ni supletorias no activadas |
| Ocupación | Camas ocupadas al cierre del día (00:00) dividido entre camas operativas, en porcentaje. Puede superar el 100 % |
| Paciente ectópico | Paciente ingresado en una cama de un servicio distinto al que le atiende |
| Pendiente de ingreso | Paciente con orden de ingreso que sigue en Urgencias por falta de cama |
| Cama supletoria | Cama adicional, prevista en el plan de contingencia, que solo se abre con autorización expresa |

## 4. Niveles de alerta

La UGC calcula cada día el nivel de alerta de cada servicio con la ocupación de cierre y con la previsión a 7 días del modelo corporativo de previsión de demanda publicado en SAS Viya.

| Nivel | Ocupación | Significado | Respuesta |
|---|---|---|---|
| Verde | Menos del 85 % | Funcionamiento normal | Gestión ordinaria |
| Amarillo | Del 85 % al 94,9 % | Presión moderada | Vigilancia diaria y refuerzo de altas antes de las 12:00 |
| Rojo | 95 % o más | Presión alta | Activación del Plan de Contingencia por Alta Ocupación (PCO-02) según sus fases |
| Crítico | Más del 100 % o desbordamiento | Saturación | Fase 3 del PCO-02 y comunicación inmediata a Dirección Gerencia |

Los umbrales del 85 % y el 95 % coinciden con la regla de riesgo «medio» y «alto» del modelo de previsión.

## 5. Asignación de camas

1. **Prioridad de asignación:** Urgencias con más de 12 horas de espera, después Urgencias con menos de 12 horas, después traslados desde UCI y, por último, ingresos programados.
2. **Ectópicos:** un servicio puede tener como máximo **10 pacientes ectópicos**. Se ubican preferentemente en servicios afines (Medicina Interna en Cirugía General o Traumatología) y el servicio de origen pasa visita diaria antes de las 11:00.
3. **Ingresos programados:** en nivel rojo, Admisión propone qué ingresos programados no urgentes pueden demorarse. La decisión corresponde siempre a la Jefatura del servicio.
4. **Altas:** objetivo de planificación del 40 % de las altas antes de las 12:00. La Hospitalización a Domicilio (HaD) se valora en todas las altas de pacientes estables.

## 6. Roles y responsabilidades

| Rol | Responsabilidad |
|---|---|
| Unidad de Gestión de Camas (supervisión) | Prepara y conduce la reunión diaria de camas, calcula el nivel de alerta y propone medidas |
| Jefaturas de servicio | Validan las altas, los ectópicos y la demora de ingresos programados de su servicio |
| Coordinación de Urgencias | Informa de los pacientes pendientes de ingreso y de sus tiempos de espera |
| Admisión | Mantiene el censo, los ectópicos y la programación de ingresos |
| Dirección de Enfermería | Autoriza y dota de personal las camas supletorias |
| Dirección Médica | Autoriza, junto con la Dirección de Enfermería, la fase 2 y la fase 3 del PCO-02 |

## 7. Comunicación

- La UGC envía el **parte diario de camas** después de la reunión de las 08:30.
- La activación de la **fase 2 o la fase 3** del PCO-02 se comunica a la Dirección General de Asistencia Sanitaria en un plazo máximo de **24 horas**, según el Plan de Invierno vigente.

## 8. Uso de herramientas de inteligencia artificial

La previsión de ocupación y los escenarios que proporcionan el modelo de SAS Viya o el Asistente de camas son **apoyo a la planificación**. No identifican pacientes ni recomiendan altas concretas. Toda medida se valida en la reunión de camas o en el Comité de Contingencia.

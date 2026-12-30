export const FAULT_PREDICTION_MODEL_CODE = 'anomaly-transformer-smd'
export const FAULT_PREDICTION_MODEL_NAME = '故障预测专用模型'

export function formatFaultPredictionModelText(value?: string | null) {
  return (value ?? '')
    .replace(/\bAnomaly[ -]Transformer(?:-smd|[ \t]*[（(]SMD[ \t]*38[ \t]*维演示[）)])?|\bAT[ \t]*模型/gi, FAULT_PREDICTION_MODEL_NAME)
    .replace(/\bAT[ \t]*(?=演示)/g, '')
    .replace(/\bAT_38D\b(?:指标)?/g, '38 维演示指标')
}

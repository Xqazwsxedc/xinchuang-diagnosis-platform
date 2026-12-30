const SQL_OPTIMIZATION_MODEL_NAME = 'SQL 优化专用模型'

export function formatOptimizationModelText(value?: string | null, modelName = SQL_OPTIMIZATION_MODEL_NAME) {
  return (value ?? '').replace(
    /(?:(?:\bQwen\/)?\bQwen2\.5-Coder-3B-Instruct\b|\bQwen\b|通义千问|千问)(?:[ \t]*(?:SQL[ \t]*优化(?:专用)?模型|模型))?/gi,
    modelName
  )
}

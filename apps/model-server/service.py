"""BentoML serving contract for the deterministic time-series anomaly check."""

import math

import bentoml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from sql_engine.contracts import CONTRACT_VERSION, SqlOptimizationRequest
from sql_engine.model_manager import ModelUnavailableError
from sql_engine.optimization_engine import QwenSqlOptimizationEngine


class TimeSeriesRequest(BaseModel):
    contractVersion: str = "1.0"
    requestId: str = Field(min_length=1)
    modelCode: str = "zscore-communication-test"
    timestamps: list[int] = Field(min_length=3, max_length=20_000)
    features: dict[str, list[float]] = Field(min_length=1, max_length=22)
    threshold: float = Field(default=1.5, gt=0)

    @model_validator(mode="after")
    def validate_feature_lengths(self):
        # Every feature is a parallel series aligned with the timestamp vector.
        expected = len(self.timestamps)
        if any(len(values) != expected for values in self.features.values()):
            raise ValueError("each feature must contain one value per timestamp")
        return self


class AnomalyPoint(BaseModel):
    metricCode: str
    index: int
    timestamp: int
    value: float
    score: float


class TimeSeriesResponse(BaseModel):
    contractVersion: str
    requestId: str
    engine: str
    modelCode: str
    modelVersion: str
    pointCount: int
    anomalies: list[AnomalyPoint]


class SqlOptimizationRequestModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    contract_version: str = Field(default=CONTRACT_VERSION, alias="contractVersion")
    request_id: str = Field(min_length=1, alias="requestId")
    model_code: str = Field(default="Qwen/Qwen2.5-Coder-3B-Instruct", alias="modelCode")
    dialect: str = "mysql"
    schema_ddl: str = Field(default="", alias="schemaDdl")
    indexes: list[str] = Field(default_factory=list)
    sql: str
    explain: str = ""
    evidence: list[dict] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    optimization_context: dict = Field(default_factory=dict, alias="optimizationContext")
    max_tokens: int = Field(default=768, ge=32, le=2048, alias="maxTokens")


class SqlOptimizationResponseModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    contract_version: str = Field(alias="contractVersion")
    request_id: str = Field(alias="requestId")
    model_code: str = Field(alias="modelCode")
    model_version: str = Field(alias="modelVersion")
    summary: str
    optimization_type: str = Field(alias="optimizationType")
    candidate_sql: str = Field(alias="candidateSql")
    index_suggestion: str = Field(alias="indexSuggestion")
    risk: str
    reasoning: str
    confidence: float
    validation: dict
    required_params: list[str] = Field(default_factory=list, alias="requiredParams")
    model_status: str = Field(default="SUCCESS", alias="modelStatus")
    warnings: list[str] = Field(default_factory=list)
    raw_output: str = Field(default="", alias="rawOutput")


@bentoml.service(name="time-series-anomaly-verification", traffic={"timeout": 300})
class TimeSeriesAnomalyService:
    """A deterministic fake model used only to verify the serving contract."""

    def __init__(self):
        self.sql_engine = QwenSqlOptimizationEngine()

    @bentoml.api
    def predict(self, request: TimeSeriesRequest, /) -> TimeSeriesResponse:
        anomalies: list[AnomalyPoint] = []
        for metric_code, values in request.features.items():
            # The communication-test model scores each point by its absolute Z-score.
            mean = sum(values) / len(values)
            variance = sum((value - mean) ** 2 for value in values) / len(values)
            standard_deviation = math.sqrt(variance)

            for index, value in enumerate(values):
                score = 0.0 if standard_deviation == 0 else abs(value - mean) / standard_deviation
                if score >= request.threshold:
                    # Keep the original index and timestamp so the platform can link the alert to a sample.
                    anomalies.append(
                        AnomalyPoint(
                            metricCode=metric_code,
                            index=index,
                            timestamp=request.timestamps[index],
                            value=value,
                            score=round(score, 6),
                        )
                    )

        # Echo the contract metadata so the Java adapter can reject mismatched responses.
        return TimeSeriesResponse(
            contractVersion=request.contractVersion,
            requestId=request.requestId,
            engine="BentoML",
            modelCode=request.modelCode,
            modelVersion="communication-test-1.0.0",
            pointCount=len(request.timestamps),
            anomalies=anomalies,
        )

    @bentoml.api(route="/api/v1/sql/optimize")
    def optimize(self, request: SqlOptimizationRequestModel) -> dict:
        try:
            result = self.sql_engine.optimize(
                SqlOptimizationRequest(
                    contract_version=request.contract_version,
                    request_id=request.request_id,
                    model_code=request.model_code,
                    dialect=request.dialect,
                    schema_ddl=request.schema_ddl,
                    indexes=request.indexes,
                    sql=request.sql,
                    explain=request.explain,
                    evidence=request.evidence,
                    constraints=request.constraints,
                    optimization_context=request.optimization_context,
                    max_tokens=request.max_tokens,
                )
            )
            return SqlOptimizationResponseModel.model_validate(result.to_dict()).model_dump(by_alias=True)
        except ModelUnavailableError as exc:
            return {
                "requestId": request.request_id,
                "errorCode": exc.code,
                "errorStage": exc.stage,
                "error": str(exc)[:300],
                "modelRequired": True,
            }
        except Exception as exc:
            return {
                "requestId": request.request_id,
                "errorCode": "internal_error",
                "errorStage": "service",
                "error": str(exc)[:300],
            }

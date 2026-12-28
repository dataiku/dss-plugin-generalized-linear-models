import pandas as pd
from flask import current_app
import time
import random
import dataiku

from .local_config import *
from .dataiku_api import dataiku_api
from .api_utils import calculate_base_levels, get_model_train_set, get_model_test_set, get_model_predicted_base, get_model_base_values_modalities_types, get_model_relativities, get_model_relativities_interaction, get_model_variable_level_stats, format_models
from chart_formatters.lift_chart import LiftChartFormatter
from model_cache.model_cache import ModelCache
from dku_visual_ml.dku_model_trainer import VisualMLModelTrainer
from dku_visual_ml.dku_model_retrival import VisualMLModelRetriver
from glm_handler.glm_data_handler import GlmDataHandler
from dku_visual_ml.dku_train_model_config import DKUVisualMLConfig
from dku_visual_ml.dku_model_deployer import VisualMLModelDeployer
from dku_visual_ml.dku_base import DataikuClientProject

class MockDataService:
    """
    Dev backend service with dummy data
    """
    def _get_mock_setup_params(self, full_model_id: str):
        if full_model_id == "model_interaction":
            return interaction_setup_params
        if full_model_id == "model_2":
            return dummy_setup_params_2
        return dummy_setup_params

    def train_model(self, request_json: dict):
        current_app.logger.info("Local set up: No model training completed")
        time.sleep(2)
        raise ValueError("Model training error: Simulated training error for testing purposes.")
        return {'message': 'Model training initiated successfully.'}
    
    def deploy_model(self, request_json: dict):
        current_app.logger.info("Local set up: No model deployment completed")
        time.sleep(2)
        return {'message': 'Model deployed successfully.'}
    
    def delete_model(self, request_json: dict):
        current_app.logger.info("Local set up: No model deletion completed")
        time.sleep(1)
        return {'message': 'Model deleted successfully.'}

    def get_latest_mltask_params(self, request_json: dict):
        current_app.logger.info("Getting Latest ML task set up parameters")
        full_model_id = request_json["id"]
        setup_params = self._get_mock_setup_params(full_model_id)
        current_app.logger.info(f"Returning Params {setup_params}")
        return setup_params
    
    def get_variables(self, request_json: dict):
        return dummy_variables
    
    def get_models(self, request_json: dict):
        return dummy_models
    
    def get_predicted_base(self, request_json: dict):
        time.sleep(1)
        variable = request_json['variable']
        dummy_df_variable = dummy_df_data[dummy_df_data['definingVariable'] == variable]
        return dummy_df_variable.to_dict('records')
    
    def get_base_values(self, request_json: dict):
        current_app.logger.info("Running Locally")
        return dummy_base_values

    def get_lift_data(self, request_json: dict):
        time.sleep(1)
        return dummy_lift_data.to_dict('records')
    
    def get_relativities(self, request_json: dict):
        return dummy_relativites.to_dict('records')
    
    def get_variable_level_stats(self, request_json: dict):
        time.sleep(1)
        current_app.logger.info("Getting Variable Level Stats")
        stats_df = pd.DataFrame(dummy_variable_level_stats)
        stats_df = stats_df.astype(object).where(pd.notnull(stats_df), None)
        result = stats_df.to_dict('records')
        current_app.logger.info(
            "[VariableStats Mock] response_type=%s len=%s sample=%s",
            type(result).__name__,
            len(result) if hasattr(result, "__len__") else "n/a",
            result[0] if isinstance(result, list) and len(result) > 0 else None,
        )
        return result
    
    def get_model_metrics(self, request_json: dict):
        return dummy_model_metrics

    def export_model(self, request_json: dict):
        data = {'Name': ['John', 'Alice', 'Bob'], 'Age': [30, 25, 35]}
        df = pd.DataFrame(data)

        # Convert DataFrame to CSV format
        csv_data = df.to_csv(index=False).encode('utf-8')

        return csv_data
    
    def export_variable_level_stats(self, request_json: dict):
        # Convert DataFrame to CSV format
        csv_data = pd.DataFrame(dummy_variable_level_stats).to_csv(index=False).encode('utf-8')

        return csv_data
    
    def export_lift_chart(self, request_json: dict):
        # Convert DataFrame to CSV format
        csv_data = pd.DataFrame(dummy_variable_level_stats).to_csv(index=False).encode('utf-8')

        return csv_data
    
    def export_one_way(self, request_json: dict):
        current_app.logger.info("Exporting one way graphs")
        csv_data = variable_level_stats_df.to_csv(index=False).encode('utf-8')
        return csv_data
    
    def get_dataset_columns(self, request_json: dict):
        # In mock mode, return columns aligned with mock model params (do not read a real DSS dataset).
        params = dummy_setup_params.get("params", {})
        cols_json = []
        for col_name, col_params in params.items():
            col_type = "categorical" if col_params.get("type") == "CATEGORY" else "numerical"
            base_level = col_params.get("baseLevel")
            options = []
            if col_type == "categorical":
                if base_level is not None:
                    options = [str(base_level), "OtherA", "OtherB"]
                else:
                    options = ["A", "B", "C"]
            else:
                if base_level is not None:
                    try:
                        base_numeric = float(base_level)
                        options = [str(base_numeric - 1), str(base_numeric), str(base_numeric + 1)]
                    except (TypeError, ValueError):
                        options = ["0", "1", "2"]
                else:
                    options = ["0", "1", "2"]

            cols_json.append({
                "column": col_name,
                "options": options,
                "baseLevel": str(base_level) if base_level is not None else options[0],
                "type": col_type,
                "minValue": None,
                "maxValue": None,
            })

        current_app.logger.info(
            f"Successfully built mock columns: {[col['column'] for col in cols_json]}"
        )
        return cols_json

    def get_project(self):
        project_key = "SOL_CLAIM_MODELING"
        return {"projectKey": project_key}
    
    def get_ml_tasks(self):
        ml_tasks = dummy_ml_tasks
        return ml_tasks
    
    def get_datasets(self):
        datasets = dummy_datasets
        return datasets
    
    def create_ml_task(self, request_json):
        ml_task = dummy_ml_tasks[0]
        return ml_task
    
    def get_variables_for_dataset(self, request_json):
        variables = dummy_variables
        return variables
    
    
class DataikuDataService:
    """
    Real Prod service connected to a visual analysis
    """
    def __init__(self):
        self.model_cache = ModelCache()
        self.dku_handler = DataikuClientProject()
        self.data_handler = GlmDataHandler()
        self.visual_ml_deployer = VisualMLModelDeployer()
    
    def train_model(self, request_json: dict):
        current_app.logger.info(f"Initialising Model Training with request {request_json}")
        
        self.visual_ml_config = DKUVisualMLConfig()
        self.visual_ml_config.update_model_parameters(request_json)

        current_app.logger.debug("Creating Visual ML Trainer")
        self.visual_ml_trainer = VisualMLModelTrainer(mltask_id=request_json["ml_task_id"], analysis_id=request_json["analysis_id"])
        self.visual_ml_trainer.update_visual_ml_config(self.visual_ml_config)

        model_details, error_message = self.visual_ml_trainer.train_model(
            code_env_string=dataiku_api.plugin_code_env,
            session_name=self.visual_ml_config.model_name_string
        )
        current_app.logger.debug(f"Model error message is {error_message}")
        current_app.logger.debug(f"Model details are {model_details}")
        
        training_status = (model_details or {}).get("status")
        if training_status == "DONE" and not error_message:
            current_app.logger.info("Model trained and cache updated")
            return {'message': 'Model training completed successfully.'}

        if not error_message:
            error_message = f"Training ended with status '{training_status or 'UNKNOWN'}'."

        current_app.logger.debug(f"Model training error: {error_message}")
        raise ValueError(f"Model training error: {error_message}")
    
    def deploy_model(self, request_json: dict):
        current_app.logger.info(f"Initialising Model Deployment with request {request_json}")
    
        model_id = request_json['id']
        input_dataset = request_json['input_dataset']
        experiment_name = request_json['experiment_name']
        self.visual_ml_deployer.set_new_active_version(model_id, input_dataset, experiment_name)

        return {'message': 'Model deployed successfully.'}
    
    def delete_model(self, request_json: dict):
        current_app.logger.info(f"Deleting Model with request {request_json}")
    
        model_id = request_json['id']
        input_dataset = request_json['input_dataset']
        experiment_name = request_json['experiment_name']
        self.visual_ml_deployer.delete_model(model_id, input_dataset, experiment_name)
        model_retriver = VisualMLModelRetriver(model_id)
        model_retriver.delete_model(model_id)

        return {'message': 'Model deleted successfully.'}
    
    def get_latest_mltask_params(self, request_json: dict):
        current_app.logger.info("Getting Latest ML task set up parameters")
        full_model_id = request_json["id"]
        
        current_app.logger.info(f"Received request for latest params for: {full_model_id}")
        
        model_retriver = VisualMLModelRetriver(full_model_id)
        setup_params = model_retriver.get_setup_params()
    
        current_app.logger.info(f"Returning setup params {setup_params}")
        return setup_params
    
    def get_variables(self, request_json: dict):
        full_model_id = request_json["id"]
        try:
            model_retriever = VisualMLModelRetriver(full_model_id)
            variables = model_retriever.get_features_used_in_modelling()
        except ValueError as e:
            current_app.logger.error(f"Validation Error: {e}")
            raise ValueError(f"Validation Error: {e}")
        
        if variables is None:
            raise ValueError("No variables returned.")
        else: 
            return variables

    def get_models(self, request_json: dict):
        ml_task_id = request_json["mlTaskId"]
        analysis_id = request_json["analysisId"]
        self.visual_ml_trainer = VisualMLModelTrainer(mltask_id=ml_task_id, analysis_id=analysis_id)
        ml_task = self.visual_ml_trainer.mltask

        current_app.logger.info(f"Mltask has : {len(self.visual_ml_trainer.mltask.get_trained_models_ids())} Models")
        
        models = format_models(ml_task)
        current_app.logger.info(f"models from global ML task is {models}")
        return models
    
    def get_predicted_base(self, request_json: dict):
        current_app.logger.info("Received a new request for data prediction.")
        current_app.logger.info(request_json)
        full_model_id = request_json["id"]
        train_test = request_json['trainTest']
        dataset = 'train' if train_test else 'test'
        variable = request_json['variable']

        current_app.logger.info(f"Model ID received: {full_model_id}")
        creation_args = {"data_handler": self.data_handler,
                        "model_cache": self.model_cache,
                        "full_model_id": full_model_id,
                        "variable": variable}
        predicted_base_variable = self.model_cache.get_or_create_cached_item(full_model_id, f'predicted_base_variable_{variable}', get_model_predicted_base, **creation_args)
        predicted_base_variable = predicted_base_variable[predicted_base_variable['dataset']==dataset]
        
        current_app.logger.info(f"Successfully generated predictions. Sample is {predicted_base_variable}")
        
        return predicted_base_variable.to_dict('records')
    
    def get_base_values(self, request_json: dict):
        full_model_id = request_json["id"]
        
        current_app.logger.info(f"Request received for base_values for {full_model_id}")

        creation_args = {"data_handler": self.data_handler,
                        "model_cache": self.model_cache,
                        "full_model_id": full_model_id}
        base_values = self.model_cache.get_or_create_cached_item(full_model_id, 'base_values_modalities_types', get_model_base_values_modalities_types, **creation_args)['base_values']
        
        base_values = [{'variable': k, 'base_level': v} for k, v in base_values.items()]

        current_app.logger.info("base_values")
        current_app.logger.info(base_values)
        return base_values
    
    def get_lift_data(self, request_json: dict):
    
        current_app.logger.info("Received a new request for lift chart data.")
        full_model_id = request_json["id"]
        nb_bins = request_json["nbBins"]
        train_test = request_json["trainTest"]
        dataset = 'train' if train_test else 'test'
        
        current_app.logger.info(f"Model ID received: {full_model_id}")
        
        model_retriever = VisualMLModelRetriver(full_model_id)
        
        lift_chart = LiftChartFormatter(
                    model_retriever,
                    self.data_handler
        )
        creation_args = {"data_handler": self.data_handler,
                            "model_cache": self.model_cache,
                            "full_model_id": full_model_id}
        train_set = self.model_cache.get_or_create_cached_item(full_model_id, 'train_set', get_model_train_set, **creation_args)
        test_set = self.model_cache.get_or_create_cached_item(full_model_id, 'test_set', get_model_test_set, **creation_args)

        lift_chart_data = lift_chart.get_lift_chart(nb_bins, train_set, test_set)
        
        lift_chart_data = lift_chart_data[lift_chart_data['dataset'] == dataset]
        current_app.logger.info(f"Successfully generated Lift chart data")
        
        return lift_chart_data.to_dict('records')
    
    def get_relativities(self, request_json: dict):
        full_model_id = request_json["id"]
        
        current_app.logger.info(f"Model ID received: {full_model_id}")
        creation_args = {"data_handler": self.data_handler,
                            "model_cache": self.model_cache,
                            "full_model_id": full_model_id}
        relativities = self.model_cache.get_or_create_cached_item(
            full_model_id,
            'relativities',
            get_model_relativities,
            **creation_args
        )['relativities_raw']
        
        relativities_df = relativities.copy()
        relativities_df.columns = ['variable', 'category', 'relativity']
        current_app.logger.info(f"relativities are {relativities_df.head()}")
        return relativities_df.to_dict('records')
    
    def get_variable_level_stats(self, request_json: dict):
        current_app.logger.info("Getting Variable Level Stats")
        full_model_id = request_json["id"]
        current_app.logger.info(f"for Model ID: {full_model_id}")

        creation_args = {"data_handler": self.data_handler,
                            "model_cache": self.model_cache,
                            "full_model_id": full_model_id}
        variable_stats = self.model_cache.get_or_create_cached_item(full_model_id, 'variable_level_stats', get_model_variable_level_stats, **creation_args)
        
        current_app.logger.info("[VariableStats Service] dataframe_shape=%s", variable_stats.shape if hasattr(variable_stats, "shape") else None)
        current_app.logger.info("[VariableStats Service] dataframe_columns=%s", list(variable_stats.columns) if hasattr(variable_stats, "columns") else None)
        variable_stats = variable_stats.astype(object).where(pd.notnull(variable_stats), None)
        result = variable_stats.to_dict('records')
        current_app.logger.info(
            "[VariableStats Service] serialized_type=%s len=%s sample=%s",
            type(result).__name__,
            len(result) if hasattr(result, "__len__") else "n/a",
            result[0] if isinstance(result, list) and len(result) > 0 else None,
        )
        return result
    
    def get_model_metrics(self, request_json: dict):
        
        model_retriever = VisualMLModelRetriver(request_json['id'])
        model_aic = model_retriever.predictor._clf.aic_value
        model_bic  = model_retriever.predictor._clf.bic_value
        model_deviance = model_retriever.predictor._clf.deviance_value

        metrics = {
            "AIC": model_aic,
            "BIC": model_bic,
            "Deviance": model_deviance
        }
        return metrics
    
    def export_model(self, request_json: dict):
        try:
            model = request_json.get("id")
            if not model:
                current_app.logger.error("error: Model ID not provided")

            creation_args = {"data_handler": self.data_handler,
                            "model_cache": self.model_cache,
                            "full_model_id": model}
            relativities_dict = self.model_cache.get_or_create_cached_item(model, 'relativities', get_model_relativities, **creation_args)['relativities_dict']
            base_values = self.model_cache.get_or_create_cached_item(model, 'base_values_modalities_types', get_model_base_values_modalities_types, **creation_args)['base_values']
            if not relativities_dict:
                current_app.logger.error("error: Model Cache not found for {model} cache only has {model_cache.keys()}")
            
            current_app.logger.info(f"Relativities dict for model {model} is {relativities_dict}.")

            def _to_float_or_none(value):
                try:
                    if value is None or pd.isna(value):
                        return None
                    return float(value)
                except (TypeError, ValueError):
                    return None

            def _is_base_match(variable, value, tolerance=1e-9):
                base_value = base_values.get(variable)
                numeric_value = _to_float_or_none(value)
                numeric_base = _to_float_or_none(base_value)
                if numeric_value is not None and numeric_base is not None:
                    return abs(numeric_value - numeric_base) <= tolerance
                return str(value) == str(base_value)
            
            nb_col = (len(relativities_dict.keys()) - 1) * 3
            variables = [col for col in relativities_dict.keys() if col != "base"]
            variable_keys = {variable: list(relativities_dict[variable].keys()) for variable in variables}
            max_len = max(len(variable_keys[variable]) for variable in variable_keys.keys())

            csv_output = ",,\n"
            csv_output += "Base,,{}\n".format(relativities_dict['base']['base'])
            csv_output += ",,\n" * 2
            csv_output += ",,,".join(variables) + ",,\n" * 2

            for i in range(max_len):
                for variable in variables:
                    if i < len(variable_keys[variable]):
                        value = sorted(variable_keys[variable])[i]
                        relativity = relativities_dict[variable][value]
                        if _is_base_match(variable, value):
                            relativity = 1.0
                        csv_output += "{},{},,".format(value, relativity)
                    else:
                        csv_output += ",,,"
                csv_output += "\n"
            
            relativities_interaction = self.model_cache.get_or_create_cached_item(model, 'relativities_interaction', get_model_relativities_interaction, **creation_args)
            
            if len(relativities_interaction) > 0:
                unique_interactions = relativities_interaction.groupby(['feature_1', 'feature_2']).count().reset_index()
                for _, interaction in unique_interactions.iterrows():
                    feature_1 = interaction['feature_1']
                    feature_2 = interaction['feature_2']
                    these_relativities = relativities_interaction[(relativities_interaction['feature_1']==feature_1) & (relativities_interaction['feature_2']==feature_2)]
                    csv_output += "{} * {}\n\n".format(feature_1, feature_2)
                    csv_output += ",,{}\n".format(feature_1)
                    sorted_value_1 = sorted(list(set(these_relativities['value_1'])))
                    csv_output += ",,{}\n{}".format(",".join([str(v) for v in sorted_value_1]), feature_2)
                    sorted_value_2 = sorted(list(set(these_relativities['value_2'])))
                    for value_2 in sorted_value_2:
                        row_values = []
                        for value_1 in sorted_value_1:
                            relativity_value = (
                                these_relativities[
                                    (these_relativities['value_1'] == value_1) &
                                    (these_relativities['value_2'] == value_2)
                                ]['relativity'].iloc[0]
                                / relativities_dict[feature_1][value_1]
                                / relativities_dict[feature_2][value_2]
                            )
                            if _is_base_match(feature_1, value_1) and _is_base_match(feature_2, value_2):
                                relativity_value = 1.0
                            row_values.append(str(relativity_value))
                        csv_output += ",{},{}\n".format(str(value_2), ",".join(row_values))
                    csv_output += "\n"                    
            
            csv_data = csv_output.encode('utf-8')

        except KeyError as e:
            current_app.logger.error(f"An error occurred: {str(e)}")
            raise KeyError(f"An error occurred: {str(e)}")

        return csv_data

    def export_variable_level_stats(self, request_json: dict):
        try:
            full_model_id = request_json["id"]
            
            current_app.logger.info(f"Model ID received: {full_model_id}")
            creation_args = {"data_handler": self.data_handler,
                            "model_cache": self.model_cache,
                            "full_model_id": full_model_id}
            df = self.model_cache.get_or_create_cached_item(full_model_id, 'variable_level_stats', get_model_variable_level_stats, **creation_args)
            current_app.logger.info(df.columns)
            df.columns = ['variable', 'value', 'relativity', 'coefficient', 'p_value', 'standard_error', 'standard_error_pct', 'weight', 'weight_pct']

            csv_data = df.to_csv(index=False, na_rep='').encode('utf-8')

        except KeyError as e:
            current_app.logger.error(f"An error occurred: {str(e)}")
            raise KeyError(f"An error occurred: {str(e)}")

        return csv_data
    
    def export_lift_chart(self, request_json: dict):
        try:
            full_model_id = request_json["id"]
            nb_bins = request_json["nbBins"]
            train_test = request_json["trainTest"]
            dataset = 'train' if train_test else 'test'

            current_app.logger.info(f"Model ID received: {full_model_id}")
            creation_args = {"data_handler": self.data_handler,
                            "model_cache": self.model_cache,
                            "full_model_id": full_model_id}
            
            model_retriever = VisualMLModelRetriver(full_model_id)
        
            lift_chart = LiftChartFormatter(
                        model_retriever,
                        self.data_handler
            )
            creation_args = {"data_handler": self.data_handler,
                                "model_cache": self.model_cache,
                                "full_model_id": full_model_id}
            train_set = self.model_cache.get_or_create_cached_item(full_model_id, 'train_set', get_model_train_set, **creation_args)
            test_set = self.model_cache.get_or_create_cached_item(full_model_id, 'test_set', get_model_test_set, **creation_args)

            lift_chart_data = lift_chart.get_lift_chart(nb_bins, train_set, test_set)
            
            lift_chart_data = lift_chart_data[lift_chart_data['dataset'] == dataset]
            csv_data = lift_chart_data.to_csv(index=False).encode('utf-8')

        except KeyError as e:
            current_app.logger.error(f"An error occurred: {str(e)}")
            raise KeyError(f"An error occurred: {str(e)}")

        return csv_data

    def export_one_way(self, request_json: dict):
        current_app.logger.info("Exporting one way graphs")
        try:
            full_model_id = request_json["id"]
            variable = request_json["variable"]
            train_test = request_json["trainTest"]
            rescale = request_json["rescale"]
            dataset = 'test' if train_test else 'train'

            current_app.logger.info(f"Model ID received: {full_model_id}")
            current_app.logger.info(f"Variable received: {variable}")
            current_app.logger.info(f"Train/Test received: {dataset}")
            current_app.logger.info(f"Rescale received: {rescale}")

            creation_args = {"data_handler": self.data_handler,
                            "model_cache": self.model_cache,
                            "full_model_id": full_model_id, 
                            "variable": variable}
            predicted_base = self.model_cache.get_or_create_cached_item(full_model_id, f'predicted_base_variable_{variable}', get_model_predicted_base, **creation_args)
            predicted_base = predicted_base[predicted_base['dataset']==dataset].copy()

            def _to_float_or_none(value):
                try:
                    if value is None or pd.isna(value):
                        return None
                    return float(value)
                except (TypeError, ValueError):
                    return None

            def _is_base_match(value, base_level, tolerance=1e-9):
                numeric_value = _to_float_or_none(value)
                numeric_base = _to_float_or_none(base_level)
                if numeric_value is not None and numeric_base is not None:
                    return abs(numeric_value - numeric_base) <= tolerance
                return str(value).strip() == str(base_level).strip()

            def _safe_divide(series, denominator):
                if denominator is None:
                    return series
                try:
                    denom = float(denominator)
                except (TypeError, ValueError):
                    return series
                if abs(denom) <= 1e-12:
                    return series
                return series / denom

            if rescale == "Base level":
                creation_args = {"data_handler": self.data_handler,
                            "model_cache": self.model_cache,
                            "full_model_id": full_model_id}
                base_values = self.model_cache.get_or_create_cached_item(full_model_id, 'base_values_modalities_types', get_model_base_values_modalities_types, **creation_args)['base_values']
                base_level = base_values.get(variable)
                base_rows = predicted_base[predicted_base['Category'].apply(lambda value: _is_base_match(value, base_level))]
                if len(base_rows) == 0:
                    current_app.logger.warning(
                        "Base-level rescaling skipped for %s: base %s not found in predicted base categories.",
                        variable,
                        base_level
                    )
                else:
                    predicted_base_denominator = base_rows.iloc[0]
                    predicted_base['observedAverage'] = _safe_divide(predicted_base['observedAverage'], predicted_base_denominator['observedAverage'])
                    predicted_base['fittedAverage'] = _safe_divide(predicted_base['fittedAverage'], predicted_base_denominator['fittedAverage'])
                    predicted_base['baseLevelPrediction'] = _safe_divide(predicted_base['baseLevelPrediction'], predicted_base_denominator['baseLevelPrediction'])
            elif rescale == "Ratio":
                valid_observed = predicted_base['observedAverage'].replace(0, np.nan)
                predicted_base['baseLevelPrediction'] = predicted_base['baseLevelPrediction'] / valid_observed
                predicted_base['fittedAverage'] = predicted_base['fittedAverage'] / valid_observed
                predicted_base['observedAverage'] = predicted_base['observedAverage'] / valid_observed
                predicted_base = predicted_base.replace([np.inf, -np.inf], np.nan).fillna({
                    'baseLevelPrediction': 0,
                    'fittedAverage': 0,
                    'observedAverage': 0
                })

            csv_data = predicted_base.to_csv(index=False).encode('utf-8')

        except KeyError as e:
            current_app.logger.error(f"An error occurred: {str(e)}")
            raise KeyError(f"An error occurred: {str(e)}")

        return csv_data
    
    def get_dataset_columns(self, request_json):
        try:
            request_json = request_json or {}
            dataset_name = request_json['dataset']
            
            current_app.logger.info(f"Training Dataset name selected is: {dataset_name}")
            
            df = dataiku.Dataset(dataset_name).get_dataframe(limit=100000)
            cols_json = calculate_base_levels(df)

            current_app.logger.info(f"Successfully retrieved column for dataset '{dataset_name}': {[col['column'] for col in cols_json]}")

            return cols_json
        
        except KeyError as e:
            current_app.logger.error(f"Error retrieving target and exposure {e}")
            raise KeyError(f'Error retrieving target and exposure : {e}')
    
    def get_project(self):
        project_key = dataiku_api.default_project.project_key
        return {"projectKey": project_key}
    
    def get_ml_tasks(self):
        ml_tasks = self.dku_handler.get_ml_tasks()
        return ml_tasks
    
    def get_datasets(self):
        datasets = self.dku_handler.get_datasets()
        return datasets
    
    def create_ml_task(self, request_json):
        self.visual_ml_config = DKUVisualMLConfig()
        self.visual_ml_trainer = VisualMLModelTrainer(self.visual_ml_config)
        self.visual_ml_config.update_model_parameters(request_json)
        self.visual_ml_trainer.create_initial_ml_task()
        ml_task_id = self.visual_ml_trainer.mltask.mltask_id
        ml_task_config = self.dku_handler.get_ml_task_config(ml_task_id)
        ml_task = self.dku_handler.format_ml_task(ml_task_config)
        current_app.logger.info(ml_task)
        return ml_task
    
    def get_variables_for_dataset(self, request_json):
        variables = self.dku_handler.get_variables_for_dataset(dataset_name=request_json['name'])
        return variables

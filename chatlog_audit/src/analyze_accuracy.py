"""
AI Chatbot Accuracy Analysis Module

This module provides tools to analyze the accuracy and quality of AI responses
from the chatlog data. It examines various components of the AI responses including:
- Answer accuracy
- Query execution results
- Token usage
- Response times
- Related question relevance
"""

import pandas as pd
import json
from pathlib import Path
from typing import Dict, List, Any, Tuple, Set
import re
from math import isnan


# --- Helper functions for answer quality heuristics ---


def parse_sql_shape(sql: str) -> Dict[str, Any]:
    """Heuristic parse to detect aggregates and grouping."""
    if not isinstance(sql, str):
        return {'has_group_by': False, 'aggregates': []}
    lowered = sql.lower()
    aggregates = []
    for agg in ['sum', 'count', 'avg', 'average', 'max', 'min']:  # simple detection
        if re.search(rf'\b{agg}\s*\(', lowered):
            aggregates.append('avg' if agg == 'average' else agg)
    has_group = 'group by' in lowered
    return {'has_group_by': has_group, 'aggregates': aggregates}


def extract_numbers(text: str) -> List[float]:
    if not isinstance(text, str):
        return []
    matches = re.findall(r'[-+]?\d[\d,]*(?:\.\d+)?', text)
    cleaned = []
    for m in matches:
        try:
            cleaned.append(float(m.replace(',', '')))
        except Exception:
            pass
    return cleaned


SCOPE_PATTERNS = [
    r'last\s+\d+\s+(day|days|week|weeks|month|months|year|years)',
    r'past\s+\d+\s+(day|days|week|weeks|month|months|year|years)',
    r'previous\s+\d+\s+(day|days|week|weeks|month|months|year|years)',
    r'this\s+(week|month|year|quarter)',
    r'current\s+(week|month|year|quarter)',
    r'last\s+(week|month|year|quarter)',
    r'yesterday', r'today', r'tomorrow'
]


def detect_scope_terms(text: str) -> Set[str]:
    if not isinstance(text, str):
        return set()
    found = set()
    lowered = text.lower()
    for pat in SCOPE_PATTERNS:
        for m in re.findall(pat, lowered):
            if isinstance(m, tuple):
                found.add(' '.join(m))
            else:
                found.add(m if isinstance(m, str) else str(m))
    return found


def is_placeholder_answer(text: str) -> bool:
    if not isinstance(text, str):
        return True
    lowered = text.strip().lower()
    if not lowered:
        return True
    placeholders = ['n/a', 'na', 'not available', 'no data', 'no result', 'unable', 'cannot', 'not sure', 'placeholder', 'sorry']
    return any(p in lowered for p in placeholders)


def is_chart_suitable(plot: str, expect_series: bool) -> bool:
    if not plot:
        return not expect_series  # okay to omit chart for scalar
    plot_lower = str(plot).lower()
    if expect_series:
        return any(k in plot_lower for k in ['line', 'bar', 'area', 'scatter'])
    # Scalar answers: table/pie/none are acceptable; line/bar less ideal
    return any(k in plot_lower for k in ['table', 'pie', 'none'])


def truncate(text: Any, limit: int = 240) -> str:
    if not isinstance(text, str):
        text = "" if text is None else str(text)
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


class ChatlogAnalyzer:
    """Analyzer for AI chatbot responses and accuracy metrics."""
    
    def __init__(self, file_path: str = None):
        """
        Initialize the analyzer with chatlog data.
        
        Parameters:
        -----------
        file_path : str, optional
            Path to the chatlogs.xlsx file
        """
        self.df = None
        self.file_path = file_path or (Path(__file__).parent / "data" / "raw" / "chatlogs.xlsx")
        self.column_map: Dict[str, str] = {}
        self.load_data()
    
    def load_data(self):
        """Load chatlog data from Excel file."""
        if not Path(self.file_path).exists():
            raise FileNotFoundError(f"File not found: {self.file_path}")
        
        self.df = pd.read_excel(self.file_path)
        self.column_map = {c.lower(): c for c in self.df.columns}
        print(f"✓ Loaded {len(self.df)} chatlog records")
        print(f"  Columns: {list(self.df.columns)}")

    def analyze_schema_and_nulls(self, required_cols: List[str] | None = None) -> Dict[str, Any]:
        """Check required columns presence and null percentages."""
        required = required_cols or ["aiResponse", "userRequest", "username", "dateTimeCreate"]
        missing = []
        resolved_required = []
        for col in required:
            actual = self.column_map.get(col.lower())
            if actual:
                resolved_required.append(actual)
            else:
                missing.append(col)

        null_pct = (self.df.isna().mean() * 100).round(2).to_dict()

        return {
            "present_columns": list(self.df.columns),
            "missing_required": missing,
            "null_percentage": null_pct,
            "checked_required": resolved_required,
        }

    def _pick(self, row: pd.Series, aliases: List[str]):
        """Return the first non-null column value matching the aliases (case-insensitive)."""
        for name in aliases:
            col = self.column_map.get(name.lower())
            if col and col in row and pd.notnull(row[col]):
                return row[col]
        return None

    def extract_components_from_row(self, row: pd.Series) -> Dict[str, Any]:
        """Extract components using explicit columns when available, falling back to parsing aiResponse."""
        ai_response = self._pick(row, ["aiResponse", "ai_response", "response_full", "ai_output"])

        components = {
            'answer': self._pick(row, ["answer", "aiAnswer", "response", "finalAnswer"]),
            'plotting_option': self._pick(row, ["plotting_option", "plotting", "chartType", "visualization"]),
            'disclaimer': self._pick(row, ["disclaimer"]),
            'sql_query': self._pick(row, ["sql_query", "sql", "query", "vql", "vql_query"]),
            'query_explanation': self._pick(row, ["query_explanation", "explanation", "vql_explanation", "output_expectation"]),
            'input_tokens': self._pick(row, ["input_tokens", "prompt_tokens"]),
            'output_tokens': self._pick(row, ["output_tokens", "completion_tokens"]),
            'related_questions': self._pick(row, ["related_questions", "suggested_questions"]) or [],
            'execution_results': self._pick(row, ["execution_results", "calc_results", "calculation", "output_rows"]),
            'data_types': self._pick(row, ["data_types", "tablesUsed", "graphs"]) or [],
            'sql_time': self._pick(row, ["sql_time", "sqlTime", "db_time"]),
            'vector_store_time': self._pick(row, ["vector_store_time", "retrieval_time", "search_time", "embedding_time"]),
            'llm_time': self._pick(row, ["llm_time", "model_time"]),
            'total_time': self._pick(row, ["total_time", "elapsed_time", "overall_time"]),
        }

        # If any key fields are still missing, try parsing the raw aiResponse text
        parsed = self.extract_ai_response_components(str(ai_response)) if ai_response is not None else {}
        if parsed:
            for key, value in parsed.items():
                if components.get(key) in (None, [], "") and value not in (None, [], ""):
                    components[key] = value

        # Normalize list-like fields that may be stored as strings
        for list_key in ['related_questions', 'data_types']:
            val = components.get(list_key)
            if isinstance(val, str):
                try:
                    loaded = json.loads(val)
                    if isinstance(loaded, list):
                        components[list_key] = loaded
                except Exception:
                    components[list_key] = [v.strip() for v in val.split('\n') if v.strip()]
        return components
    
    def get_basic_stats(self) -> Dict[str, Any]:
        """
        Get basic statistics about the chatlog dataset.
        
        Returns:
        --------
        dict
            Dictionary containing dataset statistics
        """
        stats = {
            'total_records': len(self.df),
            'unique_users': self.df['username'].nunique() if 'username' in self.df else 0,
            'unique_roles': self.df['denodoRole'].nunique() if 'denodoRole' in self.df else 0,
            'date_range': {
                'start': self.df['dateTimeCreate'].min() if 'dateTimeCreate' in self.df else None,
                'end': self.df['dateTimeCreate'].max() if 'dateTimeCreate' in self.df else None,
            }
        }
        return stats
    
    def extract_ai_response_components(self, ai_response: str) -> Dict[str, Any]:
        """
        Extract components from AI response string.
        
        This function parses the structured AI response to extract:
        - Answer
        - Plotting options
        - Disclaimer
        - SQL query
        - Query explanation
        - Input/output tokens
        - Related questions
        - Execution results
        - Execution times
        
        Parameters:
        -----------
        ai_response : str
            The full AI response string
            
        Returns:
        --------
        dict
            Dictionary with extracted components
        """
        components = {
            'answer': None,
            'plotting_option': None,
            'disclaimer': None,
            'sql_query': None,
            'query_explanation': None,
            'input_tokens': None,
            'output_tokens': None,
            'related_questions': [],
            'execution_results': None,
            'data_types': [],
            'sql_time': None,
            'vector_store_time': None,
            'llm_time': None,
            'total_time': None,
        }
        
        if not isinstance(ai_response, str):
            return components

        # Try JSON parsing first (many systems return structured JSON)
        try:
            try:
                parsed_json = json.loads(ai_response)
            except Exception:
                from ast import literal_eval
                parsed_json = literal_eval(ai_response)
            if isinstance(parsed_json, str):
                parsed_json = json.loads(parsed_json)
            if isinstance(parsed_json, dict):
                lower_keys = {k.lower(): k for k in parsed_json.keys()}
                def pick_json(aliases):
                    for name in aliases:
                        key = lower_keys.get(name.lower())
                        if key is not None:
                            return parsed_json[key]
                    return None
                components['answer'] = pick_json(["answer", "finalanswer", "response", "airesponse", "text"])
                components['plotting_option'] = pick_json(["plotting_option", "plotting", "charttype", "visualization"])
                components['disclaimer'] = pick_json(["disclaimer"])
                components['sql_query'] = pick_json(["sql_query", "sql", "query", "vql", "vql_query"])
                components['query_explanation'] = pick_json(["query_explanation", "explanation", "vql_explanation", "output_expectation"])
                
                # Extract tokens from nested "tokens" object
                tokens_obj = pick_json(["tokens"])
                if isinstance(tokens_obj, dict):
                    tokens_lower = {k.lower(): k for k in tokens_obj.keys()}
                    components['input_tokens'] = tokens_obj.get(tokens_lower.get("input_tokens"))
                    components['output_tokens'] = tokens_obj.get(tokens_lower.get("output_tokens"))
                else:
                    components['input_tokens'] = pick_json(["input_tokens", "prompt_tokens", "inputtokens", "prompttoken"])
                    components['output_tokens'] = pick_json(["output_tokens", "completion_tokens", "outputtokens", "completiontoken"])
                
                components['related_questions'] = pick_json(["related_questions", "suggested_questions", "followups"]) or []
                components['execution_results'] = pick_json(["execution_results", "calc_results", "calculation", "output_rows"])
                components['data_types'] = pick_json(["data_types", "tablesused", "graphs"]) or []
                components['sql_time'] = pick_json(["sql_time", "sqltime", "db_time"])
                components['vector_store_time'] = pick_json(["vector_store_time", "retrieval_time", "search_time", "embedding_time", "vectorsearchtime"])
                components['llm_time'] = pick_json(["llm_time", "model_time"])
                components['total_time'] = pick_json(["total_time", "elapsed_time", "overall_time", "totaltime"])
        except Exception:
            pass
        
        # Extract answer
        answer_match = re.search(r'answer[:\s]*([^(]*?)(?:plotting|disclaimer|sql|$)', ai_response, re.IGNORECASE | re.DOTALL)
        if answer_match:
            components['answer'] = answer_match.group(1).strip()
        
        # Extract plotting option
        plotting_match = re.search(r'plotting option[:\s]*(bar chart|line chart|pie chart|table|scatter|histogram)', ai_response, re.IGNORECASE)
        if plotting_match:
            components['plotting_option'] = plotting_match.group(1)
        
        # Extract disclaimer
        disclaimer_match = re.search(r'disclaimer[:\s]*([^(]*?)(?:sql query|sql|$)', ai_response, re.IGNORECASE | re.DOTALL)
        if disclaimer_match:
            components['disclaimer'] = disclaimer_match.group(1).strip()
        
        # Extract SQL query
        sql_match = re.search(r'(?:sql query|query)[:\s]*(SELECT.*?)(?:;|\n|$)', ai_response, re.IGNORECASE | re.DOTALL)
        if sql_match:
            components['sql_query'] = sql_match.group(1).strip()
        
        # Extract query explanation
        explanation_match = re.search(r'(?:query explanation|explanation)[:\s]*([^(]*?)(?:input tokens|inputtokens|$)', ai_response, re.IGNORECASE | re.DOTALL)
        if explanation_match:
            components['query_explanation'] = explanation_match.group(1).strip()
        
        # Extract token counts
        input_tokens_match = re.search(r'(?:input|prompt)[_\s-]*(?:token|tokens|token_count|tokens_count)[:\s]*(\d+)', ai_response, re.IGNORECASE)
        if input_tokens_match:
            components['input_tokens'] = int(input_tokens_match.group(1))
        
        output_tokens_match = re.search(r'(?:output|completion)[_\s-]*(?:token|tokens|token_count|tokens_count)[:\s]*(\d+)', ai_response, re.IGNORECASE)
        if output_tokens_match:
            components['output_tokens'] = int(output_tokens_match.group(1))
        
        # Extract execution times
        sql_time_match = re.search(r'(?:sql|db)[_\s-]*time[:\s]*([0-9.]+)\s*(?:ms|seconds?)', ai_response, re.IGNORECASE)
        if sql_time_match:
            components['sql_time'] = float(sql_time_match.group(1))
        
        vector_store_match = re.search(r'(?:vector[_\s-]*store|retrieval|search|embedding)[_\s-]*time[:\s]*([0-9.]+)\s*(?:ms|seconds?)', ai_response, re.IGNORECASE)
        if vector_store_match:
            components['vector_store_time'] = float(vector_store_match.group(1))
        
        llm_time_match = re.search(r'llm[_\s-]*time[:\s]*([0-9.]+)\s*(?:ms|seconds?)', ai_response, re.IGNORECASE)
        if llm_time_match:
            components['llm_time'] = float(llm_time_match.group(1))
        
        total_time_match = re.search(r'total[_\s-]*time[:\s]*([0-9.]+)\s*(?:ms|seconds?)', ai_response, re.IGNORECASE)
        if total_time_match:
            components['total_time'] = float(total_time_match.group(1))
        
        return components
    
    def analyze_response_completeness(self) -> pd.DataFrame:
        """
        Analyze the completeness of AI responses.
        
        Checks if each response contains all expected components.
        
        Returns:
        --------
        pd.DataFrame
            DataFrame with completeness metrics for each response
        """
        if not self.column_map:
            print("Warning: no response-related columns found")
            return None
        
        completeness_data = []
        
        for idx, row in self.df.iterrows():
            components = self.extract_components_from_row(row)
            
            completeness = {
                'record_id': idx,
                'has_answer': components['answer'] is not None,
                'has_sql_query': components['sql_query'] is not None,
                'has_query_explanation': components['query_explanation'] is not None,
                'has_plotting_option': components['plotting_option'] is not None,
                'has_disclaimer': components['disclaimer'] is not None,
                'has_token_info': components['input_tokens'] is not None,
                'has_execution_times': components['total_time'] is not None,
                'has_related_questions': len(components['related_questions']) > 0,
                'completeness_score': sum([
                    components['answer'] is not None,
                    components['sql_query'] is not None,
                    components['query_explanation'] is not None,
                    components['input_tokens'] is not None,
                    components['total_time'] is not None,
                ]) / 5.0,  # Core components only
            }
            completeness_data.append(completeness)
        
        return pd.DataFrame(completeness_data)
    
    def analyze_execution_performance(self) -> Dict[str, Any]:
        """
        Analyze execution performance metrics.
        
        Returns:
        --------
        dict
            Dictionary with performance statistics
        """
        if not self.column_map:
            print("Warning: no response-related columns found")
            return None
        
        execution_times = {'sql': [], 'vector_store': [], 'llm': [], 'total': []}
        
        for _, row in self.df.iterrows():
            components = self.extract_components_from_row(row)
            
            if components['sql_time']:
                execution_times['sql'].append(components['sql_time'])
            if components['vector_store_time']:
                execution_times['vector_store'].append(components['vector_store_time'])
            if components['llm_time']:
                execution_times['llm'].append(components['llm_time'])
            if components['total_time']:
                execution_times['total'].append(components['total_time'])
        
        performance_stats = {}
        for component, times in execution_times.items():
            if times:
                performance_stats[component] = {
                    'count': len(times),
                    'mean': sum(times) / len(times),
                    'min': min(times),
                    'max': max(times),
                }
        
        return performance_stats
    
    def analyze_token_usage(self) -> Dict[str, Any]:
        """
        Analyze token usage patterns.
        
        Returns:
        --------
        dict
            Dictionary with token usage statistics
        """
        if not self.column_map:
            print("Warning: no response-related columns found")
            return None
        
        input_tokens = []
        output_tokens = []
        
        for _, row in self.df.iterrows():
            components = self.extract_components_from_row(row)
            
            if components['input_tokens']:
                input_tokens.append(components['input_tokens'])
            if components['output_tokens']:
                output_tokens.append(components['output_tokens'])
        
        token_stats = {}
        
        if input_tokens:
            token_stats['input_tokens'] = {
                'count': len(input_tokens),
                'mean': sum(input_tokens) / len(input_tokens),
                'min': min(input_tokens),
                'max': max(input_tokens),
                'total': sum(input_tokens),
            }
        
        if output_tokens:
            token_stats['output_tokens'] = {
                'count': len(output_tokens),
                'mean': sum(output_tokens) / len(output_tokens),
                'min': min(output_tokens),
                'max': max(output_tokens),
                'total': sum(output_tokens),
            }
        
        return token_stats

    def analyze_answer_quality(self) -> Dict[str, Any]:
        """
        Heuristic checks on user-facing answers for quality and alignment.
        Returns counts of issues and basic distributions.
        """
        issues = {
            'placeholder_or_empty': 0,
            'too_long': 0,
            'scalar_expected_but_series_missing': 0,
            'series_expected_but_scalar': 0,
            'missing_numbers_when_aggregate': 0,
            'scope_mismatch': 0,
            'chart_not_suitable': 0,
        }
        issue_rows = {k: [] for k in issues.keys()}
        samples = {k: [] for k in issues.keys()}  # kept small for console hints

        lengths = []
        num_counts = []

        for idx, row in self.df.iterrows():
            components = self.extract_components_from_row(row)
            answer = components.get('answer')
            sql = components.get('sql_query')
            plot = components.get('plotting_option')
            user_req = self._pick(row, ["userRequest", "user_request", "prompt"]) or ''

            # placeholders / empties
            if is_placeholder_answer(answer):
                issues['placeholder_or_empty'] += 1
                issue_rows['placeholder_or_empty'].append(idx)
                if len(samples['placeholder_or_empty']) < 5:
                    samples['placeholder_or_empty'].append(idx)

            # length
            if isinstance(answer, str):
                lengths.append(len(answer))
                if len(answer) > 600:
                    issues['too_long'] += 1
                    issue_rows['too_long'].append(idx)
                    if len(samples['too_long']) < 5:
                        samples['too_long'].append(idx)

            # SQL shape expectations
            shape = parse_sql_shape(sql)
            nums = extract_numbers(answer) if answer else []
            num_counts.append(len(nums))
            scalar_expected = bool(shape['aggregates']) and not shape['has_group_by']
            series_expected = shape['has_group_by']

            if scalar_expected and len(nums) <= 1:
                issues['scalar_expected_but_series_missing'] += 1  # missing extra values ok, but ensure at least one number
                issue_rows['scalar_expected_but_series_missing'].append(idx)
                if len(samples['scalar_expected_but_series_missing']) < 5:
                    samples['scalar_expected_but_series_missing'].append(idx)
            if series_expected and len(nums) <= 1:
                issues['series_expected_but_scalar'] += 1
                issue_rows['series_expected_but_scalar'].append(idx)
                if len(samples['series_expected_but_scalar']) < 5:
                    samples['series_expected_but_scalar'].append(idx)
            if shape['aggregates'] and len(nums) == 0:
                issues['missing_numbers_when_aggregate'] += 1
                issue_rows['missing_numbers_when_aggregate'].append(idx)
                if len(samples['missing_numbers_when_aggregate']) < 5:
                    samples['missing_numbers_when_aggregate'].append(idx)

            # Scope alignment: require that any scope terms in request appear in answer
            req_scope = detect_scope_terms(user_req)
            ans_scope = detect_scope_terms(answer) if answer else set()
            if req_scope and not req_scope.intersection(ans_scope):
                issues['scope_mismatch'] += 1
                issue_rows['scope_mismatch'].append(idx)
                if len(samples['scope_mismatch']) < 5:
                    samples['scope_mismatch'].append(idx)

            # Chart suitability
            if plot is not None:
                expect_series = series_expected or (len(nums) > 1)
                if not is_chart_suitable(plot, expect_series):
                    issues['chart_not_suitable'] += 1
                    issue_rows['chart_not_suitable'].append(idx)
                    if len(samples['chart_not_suitable']) < 5:
                        samples['chart_not_suitable'].append(idx)

        total = len(self.df)
        return {
            'issue_counts': issues,
            'issue_rates': {k: (v / total) if total else 0 for k, v in issues.items()},
            'length_stats': {
                'count': len(lengths),
                'mean': sum(lengths) / len(lengths) if lengths else 0,
                'min': min(lengths) if lengths else 0,
                'max': max(lengths) if lengths else 0,
            },
            'numbers_per_answer': {
                'mean': sum(num_counts) / len(num_counts) if num_counts else 0,
                'min': min(num_counts) if num_counts else 0,
                'max': max(num_counts) if num_counts else 0,
            },
            'samples': samples,
            'issue_rows': issue_rows,
        }

    def export_issue_rows(self, aq: Dict[str, Any], output_path: Path | None = None) -> Path | None:
        """Export per-issue row ids with snippets to CSV for manual review."""
        if not aq or 'issue_rows' not in aq:
            return None
        rows = []
        for issue, ids in aq['issue_rows'].items():
            for rid in ids:
                if rid < 0 or rid >= len(self.df):
                    continue
                row = self.df.iloc[rid]
                user_req = self._pick(row, ["userRequest", "user_request", "prompt"]) or ""
                ai_resp_col = self._pick(row, ["aiResponse", "ai_response", "response_full", "ai_output"])
                ai_resp = ai_resp_col if ai_resp_col is not None else ""
                comps = self.extract_components_from_row(row)
                rows.append({
                    'issue': issue,
                    'record_id': rid,
                    'user_request_snippet': truncate(user_req, 200),
                    'airesponse_snippet': truncate(ai_resp, 200),
                    'answer_snippet': truncate(comps.get('answer', ''), 200),
                    'sql_snippet': truncate(comps.get('sql_query', ''), 200),
                })
        if not rows:
            return None
        df = pd.DataFrame(rows)
        out_path = output_path or (Path(__file__).parent / "answer_quality_issues.csv")
        df.to_csv(out_path, index=False)
        return out_path
    
    def generate_accuracy_report(self) -> Dict[str, Any]:
        """
        Generate a comprehensive accuracy analysis report.
        
        Returns:
        --------
        dict
            Dictionary with overall accuracy metrics
        """
        report = {
            'basic_stats': self.get_basic_stats(),
            'performance': self.analyze_execution_performance(),
            'token_usage': self.analyze_token_usage(),
            'schema_nulls': self.analyze_schema_and_nulls(),
            'answer_quality': self.analyze_answer_quality(),
        }
        
        completeness_df = self.analyze_response_completeness()
        if completeness_df is not None:
            report['response_completeness'] = {
                'average_completeness_score': completeness_df['completeness_score'].mean(),
                'completeness_distribution': completeness_df['completeness_score'].describe().to_dict(),
            }
        
        return report


def main():
    """Main function to demonstrate analyzer usage."""
    try:
        analyzer = ChatlogAnalyzer()
        
        # Generate and display report
        report = analyzer.generate_accuracy_report()
        
        print("\n" + "="*70)
        print("AI CHATBOT ACCURACY ANALYSIS REPORT")
        print("="*70)
        
        print("\n[BASIC STATISTICS]")
        for key, value in report['basic_stats'].items():
            print(f"  {key}: {value}")

        print("\n[SCHEMA & NULLS]")
        schema = report['schema_nulls']
        if schema:
            missing = schema.get('missing_required', [])
            print(f"  Missing required columns: {missing if missing else 'None'}")
            print("  Null % by column:")
            for col, pct in schema.get('null_percentage', {}).items():
                print(f"    {col}: {pct}%")
        
        print("\n[EXECUTION PERFORMANCE]")
        if report['performance']:
            for component, stats in report['performance'].items():
                print(f"  {component.upper()}:")
                for metric, value in stats.items():
                    print(f"    {metric}: {value:.2f}")
        
        print("\n[TOKEN USAGE]")
        if report['token_usage']:
            for token_type, stats in report['token_usage'].items():
                print(f"  {token_type}:")
                for metric, value in stats.items():
                    print(f"    {metric}: {value}")
        
        print("\n[RESPONSE COMPLETENESS]")
        if 'response_completeness' in report:
            print(f"  Average Completeness Score: {report['response_completeness']['average_completeness_score']:.2%}")

        print("\n[ANSWER QUALITY]")
        aq = report.get('answer_quality', {})
        if aq:
            print("  Issue rates (fraction of rows):")
            for k, v in aq.get('issue_rates', {}).items():
                print(f"    {k}: {v:.2%}")
            lengths = aq.get('length_stats', {})
            print("  Answer length stats:")
            print(f"    count: {lengths.get('count', 0)}")
            print(f"    mean: {lengths.get('mean', 0):.1f}")
            print(f"    min: {lengths.get('min', 0)}")
            print(f"    max: {lengths.get('max', 0)}")
            nums = aq.get('numbers_per_answer', {})
            print("  Numbers per answer:")
            print(f"    mean: {nums.get('mean', 0):.2f}")
            print(f"    min: {nums.get('min', 0)}")
            print(f"    max: {nums.get('max', 0)}")
            exported = analyzer.export_issue_rows(aq)
            if exported:
                print(f"  Issue rows CSV: {exported}")
        
        print("\n" + "="*70)
        print("Analysis complete!")
        print("="*70)
        
    except Exception as e:
        print(f"Error: {str(e)}")


if __name__ == "__main__":
    main()

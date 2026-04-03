class TrainingState {
  final String status;
  final int progress;
  final List<String> logs;
  final Map<String, dynamic>? report;
  final Map<String, dynamic>? health;
  final Map<String, dynamic>? auditSummary;
  final Map<String, dynamic>? run;
  final Map<String, dynamic>? scheduler;
  final Map<String, dynamic>? reviewQueue;
  final Map<String, dynamic>? metrics;
  final Map<String, dynamic>? observability;

  TrainingState({
    required this.status,
    required this.progress,
    required this.logs,
    this.report,
    this.health,
    this.auditSummary,
    this.run,
    this.scheduler,
    this.reviewQueue,
    this.metrics,
    this.observability,
  });

  factory TrainingState.fromJson(Map<String, dynamic> json) {
    return TrainingState(
      status: json['status'] ?? 'idle',
      progress: _toInt(json['progress']) ?? 0,
      logs: (json['logs'] as List?)?.map((e) => e.toString()).toList() ?? [],
      report: json['report'] is Map<String, dynamic>
          ? json['report'] as Map<String, dynamic>
          : json['report'] is Map
          ? Map<String, dynamic>.from(json['report'])
          : null,
      health: json['health'] is Map<String, dynamic>
          ? json['health'] as Map<String, dynamic>
          : json['health'] is Map
          ? Map<String, dynamic>.from(json['health'])
          : null,
      auditSummary: json['audit_summary'] is Map<String, dynamic>
          ? json['audit_summary'] as Map<String, dynamic>
          : json['audit_summary'] is Map
          ? Map<String, dynamic>.from(json['audit_summary'])
          : null,
      run: json['run'] is Map<String, dynamic>
          ? json['run'] as Map<String, dynamic>
          : json['run'] is Map
          ? Map<String, dynamic>.from(json['run'])
          : null,
      scheduler: json['scheduler'] is Map<String, dynamic>
          ? json['scheduler'] as Map<String, dynamic>
          : json['scheduler'] is Map
          ? Map<String, dynamic>.from(json['scheduler'])
          : null,
      reviewQueue: json['review_queue'] is Map<String, dynamic>
          ? json['review_queue'] as Map<String, dynamic>
          : json['review_queue'] is Map
          ? Map<String, dynamic>.from(json['review_queue'])
          : null,
      metrics: json['metrics'] is Map<String, dynamic>
          ? json['metrics'] as Map<String, dynamic>
          : json['metrics'] is Map
          ? Map<String, dynamic>.from(json['metrics'])
          : null,
      observability: json['observability'] is Map<String, dynamic>
          ? json['observability'] as Map<String, dynamic>
          : json['observability'] is Map
          ? Map<String, dynamic>.from(json['observability'])
          : null,
    );
  }

  bool get isQueued => status == 'queued';
  bool get isRunning => status == 'running';
  bool get isCancelRequested => status == 'cancel_requested';
  bool get isTraining => isQueued || isRunning || isCancelRequested;
  bool get isCompleted => status == 'completed';
  bool get isFailed => status == 'failed';
  bool get isCanceled => status == 'canceled';
  bool get isIdle => status == 'idle';

  bool get modelReady => health?['model_ready'] == true;
  String? get modelPath => health?['model_path']?.toString();
  String? get modelError => health?['model_error']?.toString();
  bool get hasReport => report != null;
  bool get promoted => report?['promotion']?['promoted'] == true;
  String? get promotionReason => report?['promotion']?['reason']?.toString();
  String? get reportGeneratedAt => report?['generated_at']?.toString();
  String? get currentStage => run?['current_stage']?.toString();
  String? get runSummary => run?['summary']?.toString();
  String? get runError => run?['error_message']?.toString();
  String? get nextRunAt => scheduler?['next_run_at']?.toString();
  bool get schedulerEnabled => scheduler?['enabled'] == true;

  double? get candidateMacroF1 => _readMetric('macro_f1');
  double? get candidateAccuracy => _readMetric('accuracy');
  String get primarySplit {
    final candidate = report?['evaluation']?['candidate'];
    if (candidate is Map && candidate['test']?['sample_count'] != null) {
      final testCount = _toInt(candidate['test']['sample_count']);
      if ((testCount ?? 0) > 0) return 'test';
    }
    return 'val';
  }

  double? _readMetric(String key) {
    final candidate = report?['evaluation']?['candidate'];
    if (candidate is! Map) return null;
    final split = candidate[primarySplit];
    if (split is! Map) return null;
    return _toDouble(split[key]);
  }

  int? get classCount => _toInt(auditSummary?['class_count']);
  int? get uniqueImages => _toInt(auditSummary?['unique_images']);
  int? get duplicateGroups => _toInt(auditSummary?['duplicate_groups']);
  int? get brokenFiles => _toInt(auditSummary?['broken_files']);
  double? get imbalanceRatio => _toDouble(auditSummary?['imbalance_ratio']);
  int? get pendingContributions => _toInt(reviewQueue?['pending_contributions']);
  int? get pendingFeedbacks => _toInt(reviewQueue?['pending_feedbacks']);
  int? get queueLagMs => _toInt(metrics?['queue_lag_ms']);
  Map<String, dynamic>? get predictObservability => _asMap(observability?['predict']);
  Map<String, dynamic>? get chatObservability => _asMap(observability?['chat']);
  Map<String, dynamic>? get trainingObservability =>
      _asMap(observability?['training']);
  List<Map<String, dynamic>> get recentRuntimeEvents {
    final raw = observability?['recent_events'];
    if (raw is List) {
      return raw
          .whereType<Map>()
          .map((item) => Map<String, dynamic>.from(item))
          .toList();
    }
    return const [];
  }
  double? get predictReviewRate => _toDouble(predictObservability?['review_rate']);
  double? get predictP95Ms =>
      _toDouble(_asMap(predictObservability?['latency_ms'])?['p95']);
  double? get yoloP95Ms =>
      _toDouble(_asMap(predictObservability?['yolo_ms'])?['p95']);
  double? get chatP95Ms =>
      _toDouble(_asMap(chatObservability?['latency_ms'])?['p95']);
  int get geminiTotalTokens =>
      _toInt(_asMap(chatObservability?['gemini_usage'])?['total_tokens']) ?? 0;
  Map<String, dynamic>? get qualityGate => _asMap(health?['quality_gate']);

  static int? _toInt(dynamic value) {
    if (value == null) return null;
    if (value is int) return value;
    return int.tryParse(value.toString());
  }

  static double? _toDouble(dynamic value) {
    if (value == null) return null;
    if (value is double) return value;
    if (value is int) return value.toDouble();
    return double.tryParse(value.toString());
  }

  static Map<String, dynamic>? _asMap(dynamic value) {
    if (value is Map<String, dynamic>) return value;
    if (value is Map) return Map<String, dynamic>.from(value);
    return null;
  }
}

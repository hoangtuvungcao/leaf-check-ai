class TrainingState {
  final String status;
  final int progress;
  final List<String> logs;

  TrainingState({
    required this.status,
    required this.progress,
    required this.logs,
  });

  factory TrainingState.fromJson(Map<String, dynamic> json) {
    return TrainingState(
      status: json['status'] ?? 'idle',
      progress: json['progress'] ?? 0,
      logs: (json['logs'] as List?)?.map((e) => e.toString()).toList() ?? [],
    );
  }

  bool get isTraining => status == 'training';
  bool get isCompleted => status == 'completed';
  bool get isFailed => status == 'failed';
  bool get isIdle => status == 'idle';
}

class Report {
  final int id;
  final String imagePath;
  final String diseaseName;
  final double confidence;
  final String treatmentSummary;
  final DateTime createdAt;
  final int? userId;
  final String? userName;
  final double? yoloTime;
  final double? totalTime;

  Report({
    required this.id,
    required this.imagePath,
    required this.diseaseName,
    required this.confidence,
    required this.treatmentSummary,
    required this.createdAt,
    this.userId,
    this.userName,
    this.yoloTime,
    this.totalTime,
  });

  factory Report.fromJson(Map<String, dynamic> json) {
    return Report(
      id: json['id'],
      imagePath: json['image_path'],
      diseaseName: json['disease_name'],
      confidence: (json['confidence'] ?? 0.0).toDouble(),
      treatmentSummary: json['treatment_summary'] ?? '',
      createdAt: DateTime.parse(json['created_at'].toString()),
      userId: json['user_id'],
      userName: json['user_name'],
      yoloTime: (json['yolo_time'] ?? 0.0).toDouble(),
      totalTime: (json['total_time'] ?? 0.0).toDouble(),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'image_path': imagePath,
      'disease_name': diseaseName,
      'confidence': confidence,
      'treatment_summary': treatmentSummary,
      'created_at': createdAt.toIso8601String(),
      'user_id': userId,
      'user_name': userName,
      'yolo_time': yoloTime,
      'total_time': totalTime,
    };
  }
}

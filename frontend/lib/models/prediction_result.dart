class PredictionResult {
  final String name;
  final double confidence;
  final String treatment;
  final String? imageUrl;
  final double? yoloTime;
  final double? totalTime;

  PredictionResult({
    required this.name,
    required this.confidence,
    required this.treatment,
    this.imageUrl,
    this.yoloTime,
    this.totalTime,
  });

  factory PredictionResult.fromJson(Map<String, dynamic> json) {
    return PredictionResult(
      name: json['name'],
      confidence: (json['confidence'] ?? 0.0).toDouble(),
      treatment: json['treatment'] ?? '',
      imageUrl: json['image_url'],
      yoloTime: (json['yolo_time'] ?? 0.0).toDouble(),
      totalTime: (json['total_time'] ?? 0.0).toDouble(),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'name': name,
      'confidence': confidence,
      'treatment': treatment,
      'image_url': imageUrl,
      'yolo_time': yoloTime,
      'total_time': totalTime,
    };
  }
}

class PredictionResponse {
  final bool success;
  final PredictionResult? data;
  final String? error;

  PredictionResponse({
    required this.success,
    this.data,
    this.error,
  });

  factory PredictionResponse.fromJson(Map<String, dynamic> json) {
    return PredictionResponse(
      success: json['success'],
      data:
          json['data'] != null ? PredictionResult.fromJson(json['data']) : null,
      error: json['error'],
    );
  }
}

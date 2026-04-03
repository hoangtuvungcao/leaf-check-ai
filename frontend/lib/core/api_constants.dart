class ApiConstants {
  static const String baseUrl = 'http://localhost:8000';

  static const String loginEndpoint = '/api/auth/login';
  static const String registerEndpoint = '/api/auth/register';
  static const String predictEndpoint = '/api/predict';
  static const String chatEndpoint = '/api/chat/message';
  static const String chatAnalyzeEndpoint = '/api/chat/analyze-with-yolo';
  static const String reportsEndpoint = '/api/reports_data';
  static const String reportDetailEndpoint = '/api/report';
  static const String reportDeleteEndpoint = '/api/report/delete';
  static const String reportCorrectEndpoint = '/api/report/correct';
  static const String communityMetadataEndpoint = '/api/community/metadata';
  static const String communityUploadEndpoint = '/api/community/upload';
  static const String communityListEndpoint = '/api/community/list';
  static const String communityReviewListEndpoint = '/api/community/review/list';
  static const String communityReviewContributionEndpoint =
      '/api/community/review/contribution';
  static const String communityReviewFeedbackEndpoint =
      '/api/community/review/feedback';
  static const String communityDeleteEndpoint = '/api/community/delete';
  static const String adminDashboardEndpoint = '/admin/api/dashboard';
  static const String adminTrainStartEndpoint = '/admin/train/start';
  static const String adminTrainStopEndpoint = '/admin/train/stop';
  static const String adminTrainStatusEndpoint = '/admin/train/status';
  static const String adminTrainStreamEndpoint = '/admin/train/stream';
  static const String adminSettingsEndpoint = '/admin/api/settings/update';
  static const String adminDeleteReportEndpoint = '/admin/api/delete_report';

  static Uri buildUri(String endpoint, {bool addCacheBuster = false}) {
    final path = StringBuffer('$baseUrl$endpoint');
    if (addCacheBuster) {
      final separator = endpoint.contains('?') ? '&' : '?';
      path.write('${separator}_t=${DateTime.now().millisecondsSinceEpoch}');
    }
    return Uri.parse(path.toString());
  }

  static String reportDetail(int id) => '$reportDetailEndpoint/$id';

  static String deleteReport(int id) => '$reportDeleteEndpoint/$id';

  static String correctReport(int reportId) =>
      '$reportCorrectEndpoint/$reportId';

  static String adminDeleteReport(int id) => '$adminDeleteReportEndpoint/$id';

  static String reviewContributionApprove(int id) =>
      '$communityReviewContributionEndpoint/$id/approve';

  static String reviewContributionReject(int id) =>
      '$communityReviewContributionEndpoint/$id/reject';

  static String reviewFeedbackApprove(int id) =>
      '$communityReviewFeedbackEndpoint/$id/approve';

  static String reviewFeedbackReject(int id) =>
      '$communityReviewFeedbackEndpoint/$id/reject';
}

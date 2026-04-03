import 'dart:convert';
import 'dart:async';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/dashboard_stats.dart';
import '../models/prediction_result.dart';
import '../models/report.dart';
import '../models/training_state.dart';
import 'api_constants.dart';
import 'app_navigator.dart';
import 'auth_provider.dart';

class ApiClient {
  Never _handleUnauthorized() {
    final context = navigatorKey.currentContext;
    if (context != null) {
      Provider.of<AuthProvider>(context, listen: false).logout();
      Navigator.of(
        context,
      ).pushNamedAndRemoveUntil('/login', (route) => false);
    }
    throw Exception('Phiên đăng nhập hết hạn. Vui lòng đăng nhập lại.');
  }

  Future<String?> _getToken() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString('access_token');
  }

  Future<Map<String, String>> _getHeaders() async {
    final token = await _getToken();
    return {
      'Content-Type': 'application/json',
      if (token != null) 'Authorization': 'Bearer $token',
    };
  }

  Future<dynamic> get(String endpoint) async {
    final url = ApiConstants.buildUri(endpoint, addCacheBuster: true);
    final token = await _getToken();
    final headers = {
      'Content-Type': 'application/json',
      if (token != null) 'Authorization': 'Bearer $token',
    };

    try {
      final response = await http.get(url, headers: headers);
      if (response.statusCode == 404) return null;
      return _processResponse(response);
    } catch (e) {
      throw Exception('Network error: $e');
    }
  }

  Future<dynamic> post(String endpoint, Map<String, dynamic> body) async {
    final url = ApiConstants.buildUri(endpoint);
    final headers = await _getHeaders();

    try {
      final response = await http.post(
        url,
        headers: headers,
        body: jsonEncode(body),
      );

      if (response.statusCode == 404) return null;
      return _processResponse(response);
    } catch (e) {
      throw Exception('Network error: $e');
    }
  }

  Future<Map<String, List<String>>> getMetadata() async {
    try {
      final response = await get(ApiConstants.communityMetadataEndpoint);
      if (response != null && response is Map) {
        return {
          'plants': List<String>.from(response['plants'] ?? []),
          'diseases': List<String>.from(response['diseases'] ?? []),
        };
      }
      return {'plants': [], 'diseases': []};
    } catch (e) {
      return {'plants': [], 'diseases': []};
    }
  }

  Future<dynamic> postMultipart(
    String endpoint,
    XFile file, {
    Map<String, String>? fields,
  }) async {
    final url = ApiConstants.buildUri(endpoint);
    final token = await _getToken();

    var request = http.MultipartRequest('POST', url);
    if (token != null) {
      request.headers['Authorization'] = 'Bearer $token';
    }

    if (kIsWeb) {
      final bytes = await file.readAsBytes();
      MediaType mediaType = MediaType('image', 'jpeg');
      if (file.name.toLowerCase().endsWith('.png')) {
        mediaType = MediaType('image', 'png');
      }

      request.files.add(
        http.MultipartFile.fromBytes(
          'file',
          bytes,
          filename: file.name,
          contentType: mediaType,
        ),
      );
    } else {
      String extension = file.path.split('.').last.toLowerCase();
      MediaType mediaType = MediaType('image', 'jpeg');
      if (extension == 'png') {
        mediaType = MediaType('image', 'png');
      } else if (extension == 'gif') {
        mediaType = MediaType('image', 'gif');
      }

      request.files.add(
        await http.MultipartFile.fromPath(
          'file',
          file.path,
          filename: file.name,
          contentType: mediaType,
        ),
      );
    }

    if (fields != null) {
      request.fields.addAll(fields);
    }

    try {
      final streamedResponse = await request.send();
      final response = await http.Response.fromStream(streamedResponse);
      return _processResponse(response);
    } catch (e) {
      throw Exception('Network error: $e');
    }
  }

  Future<dynamic> delete(String endpoint) async {
    final url = ApiConstants.buildUri(endpoint);
    final token = await _getToken();
    final headers = {
      'Content-Type': 'application/json',
      if (token != null) 'Authorization': 'Bearer $token',
    };

    try {
      final response = await http.delete(url, headers: headers);
      return _processResponse(response);
    } catch (e) {
      throw Exception('Network error: $e');
    }
  }

  dynamic _processResponse(http.Response response) {
    if (response.statusCode >= 200 && response.statusCode < 300) {
      if (response.body.isEmpty) return null;
      return jsonDecode(response.body);
    } else if (response.statusCode == 401) {
      return _handleUnauthorized();
    } else {
      try {
        final errorBody = jsonDecode(response.body);
        throw Exception(errorBody['detail'] ?? 'Unknown error');
      } catch (_) {
        throw Exception(
          'Error ${response.statusCode}: ${response.reasonPhrase}',
        );
      }
    }
  }

  Future<PredictionResponse> predict(XFile image) async {
    final data = await postMultipart(ApiConstants.predictEndpoint, image);
    return PredictionResponse.fromJson(data);
  }

  Future<List<Report>> getReports() async {
    final data = await get(ApiConstants.reportsEndpoint);
    if (data == null) return [];
    return (data as List).map((json) => Report.fromJson(json)).toList();
  }

  Future<Report> getReport(int id) async {
    final data = await get(ApiConstants.reportDetail(id));
    return Report.fromJson(data);
  }

  Future<void> deleteReport(int id) async {
    await delete(ApiConstants.deleteReport(id));
  }

  Future<void> correctReport(
    int reportId,
    String plantName,
    String diseaseName,
  ) async {
    await post(ApiConstants.correctReport(reportId), {
      'plant_name': plantName,
      'disease_name': diseaseName,
    });
  }

  Future<void> contributeData({
    required XFile image,
    required String plantName,
    required String diseaseName,
  }) async {
    await postMultipart(
      ApiConstants.communityUploadEndpoint,
      image,
      fields: {'plant_name': plantName, 'disease_name': diseaseName},
    );
  }

  Future<List<Map<String, dynamic>>> getCommunityData() async {
    final data = await get(ApiConstants.communityListEndpoint);
    if (data == null) return [];
    return List<Map<String, dynamic>>.from(data);
  }

  Future<void> deleteCommunityData(String filePath) async {
    await delete(
      '${ApiConstants.communityDeleteEndpoint}?file_path=${Uri.encodeComponent(filePath)}',
    );
  }

  Future<DashboardStats> getDashboardStats() async {
    final data = await get(ApiConstants.adminDashboardEndpoint);
    return DashboardStats.fromJson(data['stats']);
  }

  Future<List<Report>> getAdminReports() async {
    final data = await get(ApiConstants.adminDashboardEndpoint);
    return (data['recent_reports'] as List)
        .map((json) => Report.fromJson(json))
        .toList();
  }

  Future<List<Map<String, dynamic>>> getTopContributors() async {
    final data = await get(ApiConstants.adminDashboardEndpoint);
    return List<Map<String, dynamic>>.from(data['top_contributors']);
  }

  Future<List<Map<String, dynamic>>> getTopReporters() async {
    final data = await get(ApiConstants.adminDashboardEndpoint);
    return List<Map<String, dynamic>>.from(data['top_reporters']);
  }

  Future<Map<String, dynamic>> getSettings() async {
    final data = await get(ApiConstants.adminDashboardEndpoint);
    return data['settings'];
  }

  Future<Map<String, dynamic>> startTraining() async {
    return await post(ApiConstants.adminTrainStartEndpoint, {});
  }

  Future<Map<String, dynamic>> stopTraining() async {
    return await post(ApiConstants.adminTrainStopEndpoint, {});
  }

  Future<TrainingState> getTrainingStatus() async {
    final data = await get(ApiConstants.adminTrainStatusEndpoint);
    return TrainingState.fromJson(data);
  }

  Stream<TrainingState> streamTrainingStatus() async* {
    final url = ApiConstants.buildUri(ApiConstants.adminTrainStreamEndpoint);
    final token = await _getToken();
    final client = http.Client();
    final request = http.Request('GET', url);
    request.headers['Accept'] = 'text/event-stream';
    if (token != null) {
      request.headers['Authorization'] = 'Bearer $token';
    }

    http.StreamedResponse response;
    try {
      response = await client.send(request);
    } catch (e) {
      client.close();
      throw Exception('Network error: $e');
    }

    if (response.statusCode == 401) {
      client.close();
      _handleUnauthorized();
    }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final body = await response.stream.bytesToString();
      client.close();
      throw Exception('Error ${response.statusCode}: $body');
    }

    try {
      final lines = response.stream
          .transform(utf8.decoder)
          .transform(const LineSplitter());
      final eventLines = <String>[];

      await for (final line in lines) {
        if (line.isEmpty) {
          if (eventLines.isEmpty) {
            continue;
          }
          final dataLines = eventLines
              .where((item) => item.startsWith('data:'))
              .map((item) => item.substring(5).trimLeft())
              .toList();
          eventLines.clear();
          if (dataLines.isEmpty) {
            continue;
          }
          final payload = jsonDecode(dataLines.join('\n'));
          yield TrainingState.fromJson(Map<String, dynamic>.from(payload));
          continue;
        }
        eventLines.add(line);
      }
    } finally {
      client.close();
    }
  }

  Future<void> updateSettings({
    required double confidenceThreshold,
    required bool autoTrainEnabled,
    required int trainingIntervalHours,
    required int epochs,
    required int batchSize,
  }) async {
    await post(ApiConstants.adminSettingsEndpoint, {
      'confidence_threshold': confidenceThreshold,
      'auto_train_enabled': autoTrainEnabled,
      'training_interval_hours': trainingIntervalHours,
      'epochs': epochs,
      'batch_size': batchSize,
    });
  }

  Future<void> adminDeleteReport(int id) async {
    await delete(ApiConstants.adminDeleteReport(id));
  }

  Future<Map<String, dynamic>> sendChatMessage(
    String message,
    List<Map<String, dynamic>> history,
    String? sessionId,
  ) async {
    final data = await post(ApiConstants.chatEndpoint, {
      'tin_nhan': message,
      'session_id': sessionId,
      'lich_su': history,
    });
    return Map<String, dynamic>.from(data);
  }

  Future<Map<String, dynamic>> analyzeImageWithChatbot(
    XFile image,
    String? sessionId,
  ) async {
    final data = await postMultipart(
      ApiConstants.chatAnalyzeEndpoint,
      image,
      fields: {
        if (sessionId != null && sessionId.isNotEmpty) 'session_id': sessionId,
      },
    );
    return Map<String, dynamic>.from(data);
  }

  Future<void> sendFeedback(
    int reportId,
    String plantName,
    String diseaseName,
  ) async {
    await correctReport(reportId, plantName, diseaseName);
  }

  Future<Map<String, dynamic>> getCommunityReviewQueue() async {
    final data = await get(ApiConstants.communityReviewListEndpoint);
    return Map<String, dynamic>.from(data);
  }

  Future<void> approveContributionReview(int id, {String reviewNote = ''}) async {
    await post(ApiConstants.reviewContributionApprove(id), {
      'review_note': reviewNote,
    });
  }

  Future<void> rejectContributionReview(int id, {String reviewNote = ''}) async {
    await post(ApiConstants.reviewContributionReject(id), {
      'review_note': reviewNote,
    });
  }

  Future<void> approveFeedbackReview(int id, {String reviewNote = ''}) async {
    await post(ApiConstants.reviewFeedbackApprove(id), {
      'review_note': reviewNote,
    });
  }

  Future<void> rejectFeedbackReview(int id, {String reviewNote = ''}) async {
    await post(ApiConstants.reviewFeedbackReject(id), {
      'review_note': reviewNote,
    });
  }
}

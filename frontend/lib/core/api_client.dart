import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:image_picker/image_picker.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'api_configuration.dart';
import 'auth_provider.dart';
import 'globals.dart';
import '../models/report.dart';
import '../models/prediction_result.dart';
import '../models/dashboard_stats.dart';
import '../models/training_state.dart';

class ApiClient {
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
    final timestamp = DateTime.now().millisecondsSinceEpoch;
    final separator = endpoint.contains('?') ? '&' : '?';
    final url =
        Uri.parse('${ApiConstants.baseUrl}$endpoint${separator}_t=$timestamp');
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
    final url = Uri.parse('${ApiConstants.baseUrl}$endpoint');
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
      final response = await get('/api/community/metadata');
      if (response != null && response is Map) {
        return {
          'plants': List<String>.from(response['plants'] ?? []),
          'diseases': List<String>.from(response['diseases'] ?? []),
        };
      }
      return {'plants': [], 'diseases': []};
    } catch (e) {
      print('Error fetching metadata: $e');
      return {'plants': [], 'diseases': []};
    }
  }

  Future<dynamic> postMultipart(
    String endpoint,
    XFile file, {
    Map<String, String>? fields,
  }) async {
    final url = Uri.parse('${ApiConstants.baseUrl}$endpoint');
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

      request.files.add(http.MultipartFile.fromBytes(
        'file',
        bytes,
        filename: file.name,
        contentType: mediaType,
      ));
    } else {
      String extension = file.path.split('.').last.toLowerCase();
      MediaType mediaType = MediaType('image', 'jpeg');
      if (extension == 'png') {
        mediaType = MediaType('image', 'png');
      } else if (extension == 'gif') {
        mediaType = MediaType('image', 'gif');
      }

      request.files.add(await http.MultipartFile.fromPath(
        'file',
        file.path,
        filename: file.name,
        contentType: mediaType,
      ));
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
    final url = Uri.parse('${ApiConstants.baseUrl}$endpoint');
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
      final context = navigatorKey.currentContext;
      if (context != null) {
        Provider.of<AuthProvider>(context, listen: false).logout();

        Navigator.of(context)
            .pushNamedAndRemoveUntil('/login', (route) => false);
      }
      throw Exception('Phiên đăng nhập hết hạn. Vui lòng đăng nhập lại.');
    } else {
      try {
        final errorBody = jsonDecode(response.body);
        throw Exception(errorBody['detail'] ?? 'Unknown error');
      } catch (_) {
        throw Exception(
            'Error ${response.statusCode}: ${response.reasonPhrase}');
      }
    }
  }

  Future<PredictionResponse> predict(XFile image) async {
    final data = await postMultipart('/api/predict', image);
    return PredictionResponse.fromJson(data);
  }

  Future<List<Report>> getReports() async {
    final data = await get('/api/reports_data');
    if (data == null) return [];
    return (data as List).map((json) => Report.fromJson(json)).toList();
  }

  Future<Report> getReport(int id) async {
    final data = await get('/api/report/$id');
    return Report.fromJson(data);
  }

  Future<void> deleteReport(int id) async {
    await delete('/api/report/delete/$id');
  }

  Future<void> correctReport(
      int reportId, String plantName, String diseaseName) async {
    await post('/api/report/correct/$reportId', {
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
      '/api/community/upload',
      image,
      fields: {
        'plant_name': plantName,
        'disease_name': diseaseName,
      },
    );
  }

  Future<List<Map<String, dynamic>>> getCommunityData() async {
    final data = await get('/api/community/list');
    if (data == null) return [];
    return List<Map<String, dynamic>>.from(data);
  }

  Future<void> deleteCommunityData(String filePath) async {
    await delete(
        '/api/community/delete?file_path=${Uri.encodeComponent(filePath)}');
  }

  Future<DashboardStats> getDashboardStats() async {
    final data = await get('/admin/api/dashboard');
    return DashboardStats.fromJson(data['stats']);
  }

  Future<List<Report>> getAdminReports() async {
    final data = await get('/admin/api/dashboard');
    return (data['recent_reports'] as List)
        .map((json) => Report.fromJson(json))
        .toList();
  }

  Future<List<Map<String, dynamic>>> getTopContributors() async {
    final data = await get('/admin/api/dashboard');
    return List<Map<String, dynamic>>.from(data['top_contributors']);
  }

  Future<List<Map<String, dynamic>>> getTopReporters() async {
    final data = await get('/admin/api/dashboard');
    return List<Map<String, dynamic>>.from(data['top_reporters']);
  }

  Future<Map<String, dynamic>> getSettings() async {
    final data = await get('/admin/api/dashboard');
    return data['settings'];
  }

  Future<Map<String, dynamic>> startTraining() async {
    return await post('/admin/train/start', {});
  }

  Future<Map<String, dynamic>> stopTraining() async {
    return await post('/admin/train/stop', {});
  }

  Future<TrainingState> getTrainingStatus() async {
    final data = await get('/admin/train/status');
    return TrainingState.fromJson(data);
  }

  Future<void> updateSettings({
    required double confidenceThreshold,
    required bool autoTrainEnabled,
    required int trainingIntervalHours,
    required int epochs,
    required int batchSize,
  }) async {
    await post('/admin/api/settings/update', {
      'confidence_threshold': confidenceThreshold,
      'auto_train_enabled': autoTrainEnabled,
      'training_interval_hours': trainingIntervalHours,
      'epochs': epochs,
      'batch_size': batchSize,
    });
  }

  Future<void> adminDeleteReport(int id) async {
    await delete('/admin/api/delete_report/$id');
  }

  Future<String> sendChatMessage(
      String message, List<Map<String, dynamic>> history) async {
    final data = await post('/api/chat/message', {
      'tin_nhan': message,
      'lich_su': history,
    });
    return data['message'];
  }

  Future<String> analyzeImageWithChatbot(XFile image) async {
    final data = await postMultipart(
      '/api/chat/analyze-with-yolo',
      image,
    );
    return data['message'];
  }

  Future<void> sendFeedback(
      int reportId, String plantName, String diseaseName) async {
    await correctReport(reportId, plantName, diseaseName);
  }
}

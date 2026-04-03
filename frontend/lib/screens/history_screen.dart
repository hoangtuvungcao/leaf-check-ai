import 'dart:developer';

import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import 'package:intl/intl.dart';

import '../core/app_theme.dart';
import '../core/api_client.dart';
import '../core/api_constants.dart';
import '../models/report.dart';
import '../utils/pdf_generator.dart';
import '../widgets/disease_selection_dialog.dart';
import '../widgets/glass_card.dart';
import '../widgets/gradient_background.dart';

class HistoryScreen extends StatefulWidget {
  const HistoryScreen({super.key});

  @override
  State<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen> {
  List<String> _commonDiseases = [];
  List<String> _commonPlants = [];

  Future<void> _fetchDiseases() async {
    try {
      log('Fetching metadata from server...');
      final metadata = await _apiClient.getMetadata();
      log(
        'Received metadata: plants=${metadata['plants']?.length ?? 0}, diseases=${metadata['diseases']?.length ?? 0}',
      );
      if (mounted) {
        setState(() {
          _commonDiseases = metadata['diseases'] ?? [];
          _commonPlants = metadata['plants'] ?? [];
          log(
            'State updated: plants=$_commonPlants, diseases=${_commonDiseases.length}',
          );
        });
      }
    } catch (e) {
      log('Error fetching metadata: $e');
    }
  }

  Future<void> _showCorrectionDialog(Report report) async {
    final formKey = GlobalKey<FormState>();

    // Fetch fresh metadata before showing dialog
    log('Fetching metadata...');
    List<String> plants = [];
    List<String> diseases = [];
    try {
      final metadata = await _apiClient.getMetadata();
      plants = metadata['plants'] ?? [];
      diseases = metadata['diseases'] ?? [];
      log('Got metadata: ${plants.length} plants, ${diseases.length} diseases');
    } catch (e) {
      log('Metadata error: $e');
    }

    // Parse existing name "Plant: Disease"
    String initialPlant = "";
    String initialDisease = "";
    if (report.diseaseName.contains(':')) {
      final parts = report.diseaseName.split(':');
      initialPlant = parts[0].trim();
      initialDisease = parts[1].trim();
    } else {
      initialPlant = "Khác";
      initialDisease = report.diseaseName;
    }

    final TextEditingController _plantController = TextEditingController(
      text: initialPlant,
    );
    final TextEditingController _diseaseController = TextEditingController(
      text: initialDisease,
    );

    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text("Báo Cáo Sai Sót"),
        content: Form(
          key: formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  "Vui lòng nhập thông tin đúng để giúp AI học hỏi và cải thiện hơn:",
                  style: TextStyle(fontSize: 14),
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _plantController,
                  decoration: const InputDecoration(
                    labelText: "Tên loại cây đúng",
                    hintText: "Ví dụ: Xoài, Cà Phê...",
                    border: OutlineInputBorder(),
                    suffixIcon: Icon(Icons.arrow_drop_down),
                  ),
                  onTap: () async {
                    final result = await showDialog<String>(
                      context: context,
                      builder: (context) => DiseaseSelectionDialog(
                        diseases: plants,
                        initialSelection: _plantController.text,
                      ),
                    );
                    if (result != null) {
                      _plantController.text = result;
                    }
                  },
                  validator: (val) => (val == null || val.isEmpty)
                      ? "Vui lòng nhập tên cây"
                      : null,
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _diseaseController,
                  decoration: const InputDecoration(
                    labelText: "Tên loại bệnh đúng",
                    hintText: "Ví dụ: Thán thư, Gỉ sắt...",
                    border: OutlineInputBorder(),
                    suffixIcon: Icon(Icons.arrow_drop_down),
                  ),
                  onTap: () async {
                    final result = await showDialog<String>(
                      context: context,
                      builder: (context) => DiseaseSelectionDialog(
                        diseases: diseases,
                        initialSelection: _diseaseController.text,
                      ),
                    );
                    if (result != null) {
                      if (result.contains(':')) {
                        final parts = result.split(':');
                        _plantController.text = parts[0].trim();
                        _diseaseController.text = parts[1].trim();
                      } else {
                        _diseaseController.text = result;
                      }
                    }
                  },
                  validator: (val) => (val == null || val.isEmpty)
                      ? "Vui lòng nhập tên bệnh"
                      : null,
                ),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text("Hủy"),
          ),
          ElevatedButton(
            onPressed: () async {
              if (formKey.currentState!.validate()) {
                Navigator.pop(ctx);
                try {
                  ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(content: Text('Đang gửi đóng góp...')),
                  );

                  await _apiClient.correctReport(
                    report.id,
                    _plantController.text.trim(),
                    _diseaseController.text.trim(),
                  );

                  await _loadReports();

                  if (mounted) {
                    ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(
                        content: Text('Cảm ơn bạn! Dữ liệu đã được ghi nhận.'),
                      ),
                    );
                  }
                } catch (e) {
                  if (mounted) {
                    ScaffoldMessenger.of(
                      context,
                    ).showSnackBar(SnackBar(content: Text('Lỗi: $e')));
                  }
                }
              }
            },
            style: ElevatedButton.styleFrom(
              backgroundColor: const Color(0xFF00AA6C),
              foregroundColor: Colors.white,
            ),
            child: const Text("Gửi Đóng Góp"),
          ),
        ],
      ),
    );
  }

  final ApiClient _apiClient = ApiClient();
  List<Report> _reports = [];
  bool _isLoading = true;

  @override
  void initState() {
    super.initState();
    _loadReports();
  }

  Future<void> _loadReports() async {
    try {
      final reports = await _apiClient.getReports();
      setState(() {
        _reports = reports;
        _isLoading = false;
      });
    } catch (e) {
      if (mounted) {
        setState(() => _isLoading = false);
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text('Lỗi tải lịch sử: $e')));
      }
    }
  }

  Future<void> _deleteReport(int id) async {
    try {
      await _apiClient.deleteReport(id);
      setState(() {
        _reports.removeWhere((r) => r.id == id);
      });
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(const SnackBar(content: Text('Đã xóa báo cáo')));
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text('Lỗi xóa báo cáo: $e')));
      }
    }
  }

  void _showReportDetail(Report report) {
    showDialog(
      context: context,
      builder: (context) => Dialog(
        backgroundColor: Colors.white,
        insetPadding: const EdgeInsets.all(16),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 600),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // Header
              Container(
                padding: const EdgeInsets.all(16),
                decoration: const BoxDecoration(
                  color: Color(0xFF00AA6C),
                  borderRadius: BorderRadius.only(
                    topLeft: Radius.circular(4),
                    topRight: Radius.circular(4),
                  ),
                ),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Leaf-Check AI',
                          style: TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.bold,
                            color: Colors.white,
                          ),
                        ),
                        Text(
                          'Hệ thống chẩn đoán thông minh',
                          style: TextStyle(fontSize: 10, color: Colors.white70),
                        ),
                      ],
                    ),
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.end,
                      children: [
                        const Text(
                          'PHIẾU KẾT QUẢ',
                          style: TextStyle(fontSize: 12, color: Colors.white70),
                        ),
                        Text(
                          '#${report.id}',
                          style: const TextStyle(
                            fontSize: 14,
                            fontWeight: FontWeight.bold,
                            color: Colors.white,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),

              Flexible(
                child: SingleChildScrollView(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      // Date
                      Align(
                        alignment: Alignment.topRight,
                        child: Text(
                          'Ngày: ${DateFormat('dd/MM/yyyy HH:mm').format(report.createdAt)}',
                          style: const TextStyle(
                            color: Colors.grey,
                            fontSize: 12,
                          ),
                        ),
                      ),
                      const SizedBox(height: 16),

                      // Diagnosis Section
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.all(16),
                        decoration: BoxDecoration(
                          color: const Color(0xFFFAFAFA),
                          border: Border.all(color: Colors.grey.shade200),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Container(
                                  width: 4,
                                  height: 16,
                                  color: const Color(0xFF00AA6C),
                                  margin: const EdgeInsets.only(right: 8),
                                ),
                                const Text(
                                  'KẾT QUẢ CHẨN ĐOÁN',
                                  style: TextStyle(
                                    color: Color(0xFF00AA6C),
                                    fontWeight: FontWeight.bold,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 12),
                            if (report.imagePath.isNotEmpty)
                              Padding(
                                padding: const EdgeInsets.only(bottom: 12),
                                child: ClipRRect(
                                  borderRadius: BorderRadius.circular(8),
                                  child: Image.network(
                                    report.imagePath.startsWith('http')
                                        ? report.imagePath
                                        : "${ApiConstants.baseUrl}${report.imagePath}",
                                    height: 150,
                                    width: double.infinity,
                                    fit: BoxFit.cover,
                                    errorBuilder: (_, __, ___) =>
                                        const SizedBox(),
                                  ),
                                ),
                              ),
                            Text(
                              report.diseaseName,
                              style: const TextStyle(
                                fontSize: 22,
                                color: Color(0xFFFF5722),
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              "Độ tin cậy: ${(report.confidence * 100).toStringAsFixed(1)}%",
                              style: const TextStyle(
                                color: Color(0xFFFF5722),
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 20),

                      // Treatment Section
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.all(16),
                        decoration: BoxDecoration(
                          border: Border.all(color: Colors.grey.shade200),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Container(
                                  width: 4,
                                  height: 16,
                                  color: const Color(0xFF00AA6C),
                                  margin: const EdgeInsets.only(right: 8),
                                ),
                                const Text(
                                  'PHÁC ĐỒ ĐIỀU TRỊ',
                                  style: TextStyle(
                                    color: Color(0xFF00AA6C),
                                    fontWeight: FontWeight.bold,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 12),
                            MarkdownBody(
                              data: report.treatmentSummary,
                              styleSheet: MarkdownStyleSheet(
                                p: const TextStyle(
                                  color: Colors.black87,
                                  fontSize: 14,
                                ),
                                strong: const TextStyle(
                                  fontWeight: FontWeight.bold,
                                  color: Colors.black87,
                                ),
                                listBullet: const TextStyle(
                                  color: Colors.black87,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 20),

                      // Performance Stats Section
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.all(16),
                        decoration: BoxDecoration(
                          color: const Color(0xFFFAFAFA),
                          border: Border.all(color: Colors.grey.shade200),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Container(
                                  width: 4,
                                  height: 16,
                                  color: const Color(0xFF00AA6C),
                                  margin: const EdgeInsets.only(right: 8),
                                ),
                                const Text(
                                  'THÔNG SỐ HIỆU NĂNG',
                                  style: TextStyle(
                                    color: Color(0xFF00AA6C),
                                    fontWeight: FontWeight.bold,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 12),
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    const Text(
                                      'YOLO Inference',
                                      style: TextStyle(
                                        color: Colors.grey,
                                        fontSize: 12,
                                      ),
                                    ),
                                    Text(
                                      '${(report.yoloTime ?? 0).toStringAsFixed(3)}s',
                                      style: const TextStyle(
                                        color: Color(0xFF00AA6C),
                                        fontWeight: FontWeight.bold,
                                      ),
                                    ),
                                  ],
                                ),
                                Column(
                                  crossAxisAlignment: CrossAxisAlignment.end,
                                  children: [
                                    const Text(
                                      'Tổng thời gian',
                                      style: TextStyle(
                                        color: Colors.grey,
                                        fontSize: 12,
                                      ),
                                    ),
                                    Text(
                                      '${(report.yoloTime ?? 0).toStringAsFixed(3)}s',
                                      style: const TextStyle(
                                        color: Color(0xFF00AA6C),
                                        fontWeight: FontWeight.bold,
                                      ),
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 24),

                      // Disclaimer Footer text
                      const Center(
                        child: Text(
                          "Kết quả này được tạo tự động bởi AI và chỉ mang tính chất tham khảo.\nKết quả không chính xác?",
                          textAlign: TextAlign.center,
                          style: TextStyle(color: Colors.grey, fontSize: 10),
                        ),
                      ),
                      const SizedBox(height: 8),
                      Center(
                        child: OutlinedButton.icon(
                          onPressed: () {
                            _showCorrectionDialog(report);
                          },
                          style: OutlinedButton.styleFrom(
                            side: const BorderSide(color: Colors.redAccent),
                            foregroundColor: Colors.redAccent,
                            padding: const EdgeInsets.symmetric(
                              horizontal: 16,
                              vertical: 8,
                            ),
                          ),
                          icon: const Icon(
                            Icons.report_problem_outlined,
                            size: 16,
                          ),
                          label: const Text(
                            'Báo cáo sai sót & Đóng góp dữ liệu',
                            style: TextStyle(fontSize: 12),
                          ),
                        ),
                      ),
                      const SizedBox(height: 8),
                      const Center(
                        child: Text(
                          "Vui lòng tham vấn ý kiến kỹ sư nông nghiệp trước khi sử dụng thuốc bảo vệ thực vật.\nLeaf-Check AI | Liên hệ: support@bacsycay.click",
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            color: Colors.grey,
                            fontSize: 10,
                            fontStyle: FontStyle.italic,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              // Footer Actions
              Padding(
                padding: const EdgeInsets.all(16),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.end,
                  children: [
                    TextButton(
                      onPressed: () => Navigator.pop(context),
                      child: const Text('Đóng'),
                    ),
                    const SizedBox(width: 8),
                    ElevatedButton.icon(
                      onPressed: () {
                        // Close dialog first if desired, or keep open
                        PdfGenerator.generateAndPrintReport(report);
                      },
                      style: ElevatedButton.styleFrom(
                        backgroundColor: const Color(0xFF00AA6C),
                        foregroundColor: Colors.white,
                      ),
                      icon: const Icon(Icons.print, size: 18),
                      label: const Text('In Phiếu / PDF'),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text("Lịch Sử Khám Bệnh"),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => Navigator.of(context).pop(),
        ),
      ),
      body: GradientBackground(
        child: _isLoading
            ? const Center(child: CircularProgressIndicator())
            : _reports.isEmpty
            ? Center(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    const Text(
                      "Chưa có lịch sử khám bệnh cho cây nào.",
                      style: TextStyle(color: Colors.white70, fontSize: 16),
                    ),
                    const SizedBox(height: 16),
                    ElevatedButton(
                      onPressed: () => Navigator.of(context).pop(),
                      child: const Text("Khám Bệnh Cho Cây Ngay"),
                    ),
                  ],
                ),
              )
            : ListView.builder(
                padding: const EdgeInsets.all(16),
                itemCount: _reports.length,
                itemBuilder: (context, index) {
                  final report = _reports[index];
                  String imageUrl = report.imagePath;
                  if (!imageUrl.startsWith('http')) {
                    imageUrl = "${ApiConstants.baseUrl}$imageUrl";
                  }

                  return Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: GlassCard(
                      padding: const EdgeInsets.all(12),
                      child: Padding(
                        padding: const EdgeInsets.all(4.0),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.center,
                          children: [
                            ClipRRect(
                              borderRadius: BorderRadius.circular(12),
                              child: Image.network(
                                imageUrl,
                                width: 80,
                                height: 80,
                                fit: BoxFit.cover,
                                errorBuilder: (_, __, ___) => Container(
                                  color: Colors.white10,
                                  width: 80,
                                  height: 80,
                                  child: const Icon(
                                    Icons.image_not_supported,
                                    color: Colors.white54,
                                  ),
                                ),
                              ),
                            ),
                            const SizedBox(width: 16),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    children: [
                                      const Icon(
                                        Icons.calendar_today,
                                        size: 12,
                                        color: Colors.white54,
                                      ),
                                      const SizedBox(width: 4),
                                      Text(
                                        DateFormat(
                                          'dd/MM/yyyy HH:mm',
                                        ).format(report.createdAt),
                                        style: const TextStyle(
                                          color: Colors.white54,
                                          fontSize: 12,
                                        ),
                                      ),
                                    ],
                                  ),
                                  const SizedBox(height: 6),
                                  Text(
                                    report.diseaseName,
                                    style: const TextStyle(
                                      color: Colors.white,
                                      fontWeight: FontWeight.bold,
                                      fontSize: 18,
                                    ),
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                  const SizedBox(height: 4),
                                  Row(
                                    children: [
                                      Icon(
                                        Icons.verified,
                                        size: 14,
                                        color: report.confidence > 0.8
                                            ? AppTheme.success
                                            : AppTheme.warning,
                                      ),
                                      const SizedBox(width: 4),
                                      Text(
                                        "${(report.confidence * 100).toStringAsFixed(1)}% Tin cậy",
                                        style: TextStyle(
                                          color: report.confidence > 0.8
                                              ? AppTheme.success
                                              : AppTheme.warning,
                                          fontSize: 13,
                                          fontWeight: FontWeight.w600,
                                        ),
                                      ),
                                    ],
                                  ),
                                  if (report.yoloTime != null &&
                                      report.yoloTime! > 0)
                                    Padding(
                                      padding: const EdgeInsets.only(top: 4),
                                      child: Row(
                                        children: [
                                          const Icon(
                                            Icons.bolt,
                                            size: 12,
                                            color: AppTheme.secondary,
                                          ),
                                          const SizedBox(width: 4),
                                          Text(
                                            "AI: ${report.yoloTime!.toStringAsFixed(3)}s",
                                            style: const TextStyle(
                                              color: AppTheme.secondary,
                                              fontSize: 11,
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                ],
                              ),
                            ),
                            Column(
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                IconButton(
                                  icon: const Icon(
                                    Icons.visibility_outlined,
                                    color: Colors.white,
                                  ),
                                  onPressed: () => _showReportDetail(report),
                                  tooltip: 'Xem',
                                  padding: EdgeInsets.zero,
                                  constraints: const BoxConstraints(),
                                  style: IconButton.styleFrom(
                                    tapTargetSize:
                                        MaterialTapTargetSize.shrinkWrap,
                                  ),
                                ),
                                const SizedBox(height: 16),
                                IconButton(
                                  icon: const Icon(
                                    Icons.delete_outline,
                                    color: AppTheme.danger,
                                  ),
                                  onPressed: () async {
                                    final confirm = await showDialog<bool>(
                                      context: context,
                                      builder: (ctx) => AlertDialog(
                                        title: const Text("Xác nhận"),
                                        content: const Text(
                                          "Bạn có chắc chắn muốn xóa?",
                                        ),
                                        actions: [
                                          TextButton(
                                            onPressed: () =>
                                                Navigator.pop(ctx, false),
                                            child: const Text("Hủy"),
                                          ),
                                          TextButton(
                                            onPressed: () =>
                                                Navigator.pop(ctx, true),
                                            child: const Text(
                                              "Xóa",
                                              style: TextStyle(
                                                color: Colors.red,
                                              ),
                                            ),
                                          ),
                                        ],
                                      ),
                                    );
                                    if (confirm == true) {
                                      _deleteReport(report.id);
                                    }
                                  },
                                  tooltip: 'Xóa',
                                  padding: EdgeInsets.zero,
                                  constraints: const BoxConstraints(),
                                  style: IconButton.styleFrom(
                                    tapTargetSize:
                                        MaterialTapTargetSize.shrinkWrap,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(width: 8),
                          ],
                        ),
                      ),
                    ),
                  );
                },
              ),
      ),
    );
  }
}

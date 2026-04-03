import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/api_constants.dart';
import '../../core/app_theme.dart';
import '../../models/report.dart';
import '../../widgets/disease_selection_dialog.dart';
import '../../widgets/glass_card.dart';

class DataTab extends StatefulWidget {
  const DataTab({super.key});

  @override
  State<DataTab> createState() => _DataTabState();
}

class _DataTabState extends State<DataTab> with SingleTickerProviderStateMixin {
  final ApiClient _apiClient = ApiClient();
  late TabController _tabController;

  List<Report> _reports = [];
  List<Map<String, dynamic>> _communityData = [];
  Map<String, dynamic> _reviewQueue = {};

  bool _isLoading = true;
  String? _error;
  List<String> _commonDiseases = [];
  List<String> _commonPlants = [];

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 3, vsync: this);
    _loadData();
  }

  @override
  void dispose() {
    _tabController.dispose();
    super.dispose();
  }

  Future<void> _loadData() async {
    setState(() => _isLoading = true);
    try {
      final reportsFuture = _apiClient.getAdminReports();
      final communityFuture = _apiClient.getCommunityData();
      final metadataFuture = _apiClient.getMetadata();
      final reviewFuture = _apiClient.getCommunityReviewQueue();

      final results = await Future.wait([
        reportsFuture,
        communityFuture,
        metadataFuture,
        reviewFuture,
      ]);

      if (mounted) {
        setState(() {
          _reports = results[0] as List<Report>;
          _communityData = results[1] as List<Map<String, dynamic>>;
          final metadata = results[2] as Map<String, List<String>>;
          _commonDiseases = metadata['diseases'] ?? [];
          _commonPlants = metadata['plants'] ?? [];
          _reviewQueue = Map<String, dynamic>.from(results[3] as Map);
          _isLoading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _isLoading = false;
        });
      }
    }
  }

  List<Map<String, dynamic>> get _pendingContributions =>
      List<Map<String, dynamic>>.from(_reviewQueue['contributions'] ?? const []);

  List<Map<String, dynamic>> get _pendingFeedbacks =>
      List<Map<String, dynamic>>.from(_reviewQueue['feedbacks'] ?? const []);

  Future<void> _approveContribution(int id) async {
    await _apiClient.approveContributionReview(id);
    await _loadData();
  }

  Future<void> _rejectContribution(int id) async {
    await _apiClient.rejectContributionReview(id);
    await _loadData();
  }

  Future<void> _approveFeedback(int id) async {
    await _apiClient.approveFeedbackReview(id);
    await _loadData();
  }

  Future<void> _rejectFeedback(int id) async {
    await _apiClient.rejectFeedbackReview(id);
    await _loadData();
  }

  Future<void> _deleteReport(int id) async {
    try {
      await _apiClient.adminDeleteReport(id);

      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(const SnackBar(content: Text('Đã xóa phiếu khám')));
        _loadData();
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text('Lỗi: $e')));
      }
    }
  }

  Future<void> _confirmDelete(int id) async {
    return showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (BuildContext context) {
        return AlertDialog(
          backgroundColor: const Color(0xFF1E293B),
          title: const Text(
            'Xác nhận xóa',
            style: TextStyle(color: Colors.white),
          ),
          content: const SingleChildScrollView(
            child: ListBody(
              children: <Widget>[
                Text(
                  'Bạn có chắc chắn muốn xóa phiếu khám này không?',
                  style: TextStyle(color: Colors.white70),
                ),
                Text(
                  'Hành động này không thể hoàn tác.',
                  style: TextStyle(color: Colors.white54, fontSize: 12),
                ),
              ],
            ),
          ),
          actions: <Widget>[
            TextButton(
              child: const Text('Hủy', style: TextStyle(color: Colors.white54)),
              onPressed: () {
                Navigator.of(context).pop();
              },
            ),
            TextButton(
              child: const Text('Xóa', style: TextStyle(color: Colors.red)),
              onPressed: () {
                Navigator.of(context).pop();
                _deleteReport(id);
              },
            ),
          ],
        );
      },
    );
  }

  Future<void> _deleteCommunityImage(String path) async {
    try {
      await _apiClient.deleteCommunityData(path);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Đã xóa dữ liệu cộng đồng')),
        );
        _loadData();
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text('Lỗi: $e')));
      }
    }
  }

  Future<void> _confirmDeleteCommunityImage(String path) async {
    return showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (BuildContext context) {
        return AlertDialog(
          backgroundColor: const Color(0xFF1E293B),
          title: const Text(
            'Xác nhận xóa',
            style: TextStyle(color: Colors.white),
          ),
          content: const Text(
            'Bạn có chắc chắn muốn xóa ảnh này không?',
            style: TextStyle(color: Colors.white70),
          ),
          actions: <Widget>[
            TextButton(
              child: const Text('Hủy', style: TextStyle(color: Colors.white54)),
              onPressed: () => Navigator.of(context).pop(),
            ),
            TextButton(
              child: const Text('Xóa', style: TextStyle(color: Colors.red)),
              onPressed: () {
                Navigator.of(context).pop();
                _deleteCommunityImage(path);
              },
            ),
          ],
        );
      },
    );
  }

  Future<void> _showFeedbackDialog(Report report) async {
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

    final plantController = TextEditingController(text: initialPlant);
    final diseaseController = TextEditingController(text: initialDisease);

    return showDialog(
      context: context,
      builder: (context) {
        bool isSubmitting = false;
        return StatefulBuilder(
          builder: (context, setState) {
            return AlertDialog(
              backgroundColor: const Color(0xFF1E293B),
              title: const Text(
                'Báo Cáo Kết Quả Sai',
                style: TextStyle(color: Colors.redAccent),
              ),
              content: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Text(
                    'Dữ liệu đóng góp sẽ giúp AI học hỏi tốt hơn.',
                    style: TextStyle(color: Colors.white70),
                  ),
                  const SizedBox(height: 16),
                  TextField(
                    controller: plantController,
                    readOnly: true,
                    style: const TextStyle(color: Colors.white),
                    decoration: const InputDecoration(
                      labelText: 'Tên cây đúng',
                      labelStyle: TextStyle(color: Colors.white54),
                      suffixIcon: Icon(
                        Icons.arrow_drop_down,
                        color: Colors.white54,
                      ),
                      enabledBorder: UnderlineInputBorder(
                        borderSide: BorderSide(color: Colors.white24),
                      ),
                    ),
                    onTap: () async {
                      final result = await showDialog<String>(
                        context: context,
                        builder: (context) => DiseaseSelectionDialog(
                          diseases: _commonPlants,
                          initialSelection: plantController.text,
                        ),
                      );
                      if (result != null) {
                        plantController.text = result;
                      }
                    },
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: diseaseController,
                    readOnly: true,
                    style: const TextStyle(color: Colors.white),
                    decoration: const InputDecoration(
                      labelText: 'Tên bệnh đúng',
                      labelStyle: TextStyle(color: Colors.white54),
                      suffixIcon: Icon(
                        Icons.arrow_drop_down,
                        color: Colors.white54,
                      ),
                      enabledBorder: UnderlineInputBorder(
                        borderSide: BorderSide(color: Colors.white24),
                      ),
                    ),
                    onTap: () async {
                      final result = await showDialog<String>(
                        context: context,
                        builder: (context) => DiseaseSelectionDialog(
                          diseases: _commonDiseases,
                          initialSelection: diseaseController.text,
                        ),
                      );
                      if (result != null) {
                        diseaseController.text = result;
                      }
                    },
                  ),
                ],
              ),
              actions: [
                TextButton(
                  child: const Text(
                    'Hủy',
                    style: TextStyle(color: Colors.white54),
                  ),
                  onPressed: () => Navigator.pop(context),
                ),
                ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: Colors.redAccent,
                    foregroundColor: Colors.white,
                  ),
                  onPressed: isSubmitting
                      ? null
                      : () async {
                          if (plantController.text.isEmpty ||
                              diseaseController.text.isEmpty) {
                            ScaffoldMessenger.of(context).showSnackBar(
                              const SnackBar(
                                content: Text('Vui lòng nhập đầy đủ thông tin'),
                              ),
                            );
                            return;
                          }

                          setState(() => isSubmitting = true);

                          try {
                            await _apiClient.sendFeedback(
                              report.id,
                              plantController.text,
                              diseaseController.text,
                            );

                            if (context.mounted) {
                              Navigator.pop(context);
                              ScaffoldMessenger.of(context).showSnackBar(
                                const SnackBar(
                                  content: Text('Cảm ơn bạn đã đóng góp!'),
                                ),
                              );
                            }
                          } catch (e) {
                            if (context.mounted) {
                              ScaffoldMessenger.of(context).showSnackBar(
                                SnackBar(content: Text('Lỗi: $e')),
                              );
                              setState(() => isSubmitting = false);
                            }
                          }
                        },
                  child: isSubmitting
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(
                            color: Colors.white,
                            strokeWidth: 2,
                          ),
                        )
                      : const Text('Gửi Báo Cáo'),
                ),
              ],
            );
          },
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const Center(
        child: CircularProgressIndicator(color: AppTheme.primary),
      );
    }

    if (_error != null) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.error_outline, color: Colors.red, size: 48),
            const SizedBox(height: 16),
            Text('Lỗi: $_error', style: const TextStyle(color: Colors.white70)),
            TextButton(onPressed: _loadData, child: const Text("Thử lại")),
          ],
        ),
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          'Quản Lý Dữ Liệu',
          style: TextStyle(
            fontSize: 28,
            fontWeight: FontWeight.bold,
            color: Colors.white,
          ),
        ),
        const SizedBox(height: 24),
        Container(
          height: 40,
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: 0.1),
            borderRadius: BorderRadius.circular(20),
          ),
          child: TabBar(
            controller: _tabController,
            indicator: BoxDecoration(
              borderRadius: BorderRadius.circular(20),
              color: AppTheme.primary,
            ),
            labelColor: Colors.white,
            unselectedLabelColor: Colors.white70,
            tabs: const [
              Tab(text: "Phiếu Khám Gần Đây"),
              Tab(text: "Dữ Liệu Cộng Đồng"),
              Tab(text: "Hàng Chờ Duyệt"),
            ],
          ),
        ),
        const SizedBox(height: 24),
        Expanded(
          child: TabBarView(
            controller: _tabController,
            children: [
              _buildReportsTab(),
              _buildCommunityTab(),
              _buildReviewQueueTab(),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildReportsTab() {
    return SingleChildScrollView(
      child: GlassCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (_reports.isEmpty)
              const Padding(
                padding: EdgeInsets.all(32.0),
                child: Center(
                  child: Text(
                    'Chưa có dữ liệu',
                    style: TextStyle(color: Colors.white54),
                  ),
                ),
              )
            else
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: DataTable(
                  headingRowColor: WidgetStateProperty.all(
                    Colors.white.withValues(alpha: 0.05),
                  ),
                  dataRowColor: WidgetStateProperty.all(Colors.transparent),
                  columns: const [
                    DataColumn(
                      label: Text(
                        'ID',
                        style: TextStyle(color: Colors.white70),
                      ),
                    ),
                    DataColumn(
                      label: Text(
                        'Thời Gian',
                        style: TextStyle(color: Colors.white70),
                      ),
                    ),
                    DataColumn(
                      label: Text(
                        'Chẩn Đoán',
                        style: TextStyle(color: Colors.white70),
                      ),
                    ),
                    DataColumn(
                      label: Text(
                        'Người Dùng',
                        style: TextStyle(color: Colors.white70),
                      ),
                    ),
                    DataColumn(
                      label: Text(
                        'Thao Tác',
                        style: TextStyle(color: Colors.white70),
                      ),
                    ),
                  ],
                  rows: _reports.map((report) {
                    return DataRow(
                      key: ValueKey(report.id),
                      cells: [
                        DataCell(
                          Text(
                            '#${report.id}',
                            style: const TextStyle(
                              color: Colors.white,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                        ),
                        DataCell(
                          Text(
                            DateFormat(
                              'dd/MM/yyyy HH:mm',
                            ).format(report.createdAt),
                            style: const TextStyle(color: Colors.white70),
                          ),
                        ),
                        DataCell(
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 8,
                              vertical: 4,
                            ),
                            decoration: BoxDecoration(
                              color: Colors.white10,
                              borderRadius: BorderRadius.circular(4),
                              border: Border.all(color: Colors.white24),
                            ),
                            child: Text(
                              report.diseaseName,
                              style: const TextStyle(color: Colors.white),
                            ),
                          ),
                        ),
                        DataCell(
                          Row(
                            children: [
                              CircleAvatar(
                                radius: 12,
                                backgroundColor: AppTheme.primary,
                                child: Text(
                                  (report.userName ?? 'User')
                                      .substring(0, 1)
                                      .toUpperCase(),
                                  style: const TextStyle(
                                    fontSize: 10,
                                    color: Colors.white,
                                  ),
                                ),
                              ),
                              const SizedBox(width: 8),
                              Text(
                                report.userName ?? 'Khách',
                                style: const TextStyle(color: Colors.white70),
                              ),
                            ],
                          ),
                        ),
                        DataCell(
                          Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              IconButton(
                                icon: const Icon(
                                  Icons.feedback_outlined,
                                  color: Colors.orangeAccent,
                                  size: 20,
                                ),
                                onPressed: () => _showFeedbackDialog(report),
                              ),
                              IconButton(
                                icon: const Icon(
                                  Icons.delete_outline,
                                  color: Colors.redAccent,
                                  size: 20,
                                ),
                                onPressed: () => _confirmDelete(report.id),
                              ),
                            ],
                          ),
                        ),
                      ],
                    );
                  }).toList(),
                ),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildCommunityTab() {
    if (_communityData.isEmpty) {
      return const Center(
        child: Text(
          "Chưa có dữ liệu đóng góp từ cộng đồng.",
          style: TextStyle(color: Colors.white54),
        ),
      );
    }

    const String kBaseUrl = ApiConstants.baseUrl;

    return GridView.builder(
      padding: const EdgeInsets.all(8),
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 4,
        childAspectRatio: 1,
        crossAxisSpacing: 16,
        mainAxisSpacing: 16,
      ),
      itemCount: _communityData.length,
      itemBuilder: (context, index) {
        final item = _communityData[index];
        final url = item['url'] as String;
        final label = item['label'] as String;

        final fullUrl = url.startsWith("http") ? url : "$kBaseUrl$url";

        return GlassCard(
          key: ValueKey(url),
          padding: EdgeInsets.zero,
          child: Stack(
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Expanded(
                    child: ClipRRect(
                      borderRadius: const BorderRadius.vertical(
                        top: Radius.circular(16),
                      ),
                      child: Image.network(
                        fullUrl,
                        fit: BoxFit.cover,
                        errorBuilder: (context, error, stackTrace) {
                          return const Center(
                            child: Icon(
                              Icons.broken_image,
                              color: Colors.white24,
                            ),
                          );
                        },
                      ),
                    ),
                  ),
                  Padding(
                    padding: const EdgeInsets.all(8.0),
                    child: Text(
                      label,
                      style: const TextStyle(color: Colors.white, fontSize: 12),
                      overflow: TextOverflow.ellipsis,
                      textAlign: TextAlign.center,
                    ),
                  ),
                ],
              ),
              Positioned(
                top: 4,
                right: 4,
                child: GestureDetector(
                  onTap: () => _confirmDeleteCommunityImage(url),
                  child: Container(
                    padding: const EdgeInsets.all(4),
                    decoration: const BoxDecoration(
                      color: Colors.redAccent,
                      shape: BoxShape.circle,
                    ),
                    child: const Icon(
                      Icons.delete,
                      color: Colors.white,
                      size: 16,
                    ),
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  Widget _buildReviewQueueTab() {
    if (_pendingContributions.isEmpty && _pendingFeedbacks.isEmpty) {
      return const Center(
        child: Text(
          "Không có dữ liệu nào đang chờ duyệt.",
          style: TextStyle(color: Colors.white54),
        ),
      );
    }

    return SingleChildScrollView(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (_pendingContributions.isNotEmpty) ...[
            const Text(
              'Đóng góp cộng đồng chờ duyệt',
              style: TextStyle(
                color: Colors.white,
                fontSize: 18,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 12),
            ..._pendingContributions.map(_buildContributionReviewCard),
            const SizedBox(height: 24),
          ],
          if (_pendingFeedbacks.isNotEmpty) ...[
            const Text(
              'Correction / feedback chờ duyệt',
              style: TextStyle(
                color: Colors.white,
                fontSize: 18,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 12),
            ..._pendingFeedbacks.map(_buildFeedbackReviewCard),
          ],
        ],
      ),
    );
  }

  Widget _buildContributionReviewCard(Map<String, dynamic> item) {
    final label = item['class_label']?.toString() ?? '';
    final plant = item['plant_name']?.toString() ?? '';
    final disease = item['disease_name']?.toString() ?? '';
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: GlassCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Contribution #${item['id']}',
              style: const TextStyle(
                color: Colors.white,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              '$plant - $disease',
              style: const TextStyle(color: Colors.white70),
            ),
            const SizedBox(height: 4),
            Text(
              label,
              style: const TextStyle(color: Colors.white54, fontSize: 12),
            ),
            if (item['description'] != null) ...[
              const SizedBox(height: 8),
              Text(
                item['description'].toString(),
                style: const TextStyle(color: Colors.white60),
              ),
            ],
            const SizedBox(height: 12),
            Row(
              children: [
                ElevatedButton.icon(
                  onPressed: () => _approveContribution(item['id'] as int),
                  icon: const Icon(Icons.check, size: 16),
                  label: const Text('Duyệt'),
                ),
                const SizedBox(width: 12),
                OutlinedButton.icon(
                  onPressed: () => _rejectContribution(item['id'] as int),
                  icon: const Icon(Icons.close, size: 16),
                  label: const Text('Từ chối'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildFeedbackReviewCard(Map<String, dynamic> item) {
    final correction = item['user_correction']?.toString() ?? '';
    final aiPrediction = item['ai_prediction']?.toString() ?? 'N/A';
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: GlassCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Feedback #${item['id']}',
              style: const TextStyle(
                color: Colors.white,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              'AI dự đoán: $aiPrediction',
              style: const TextStyle(color: Colors.white70),
            ),
            const SizedBox(height: 4),
            Text(
              'Người dùng sửa: $correction',
              style: const TextStyle(color: Colors.orangeAccent),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                ElevatedButton.icon(
                  onPressed: () => _approveFeedback(item['id'] as int),
                  icon: const Icon(Icons.check, size: 16),
                  label: const Text('Duyệt'),
                ),
                const SizedBox(width: 12),
                OutlinedButton.icon(
                  onPressed: () => _rejectFeedback(item['id'] as int),
                  icon: const Icon(Icons.close, size: 16),
                  label: const Text('Từ chối'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

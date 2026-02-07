import 'package:flutter/material.dart';
import '../../core/api_client.dart';
import '../../models/dashboard_stats.dart';
import '../../core/app_theme.dart';
import '../../widgets/stat_card.dart';
import '../../widgets/glass_card.dart';

class OverviewTab extends StatefulWidget {
  const OverviewTab({super.key});

  @override
  State<OverviewTab> createState() => _OverviewTabState();
}

class _OverviewTabState extends State<OverviewTab> {
  final ApiClient _apiClient = ApiClient();
  DashboardStats? _stats;
  List<Map<String, dynamic>> _topContributors = [];
  List<Map<String, dynamic>> _topReporters = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  Future<void> _loadData() async {
    try {
      final stats = await _apiClient.getDashboardStats();
      final contributors = await _apiClient.getTopContributors();
      final reporters = await _apiClient.getTopReporters();

      if (mounted) {
        setState(() {
          _stats = stats;
          _topContributors = contributors;
          _topReporters = reporters;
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

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const Center(
          child: CircularProgressIndicator(color: AppTheme.primary));
    }

    if (_error != null) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.error_outline, color: Colors.red, size: 48),
            const SizedBox(height: 16),
            Text('Lỗi: $_error', style: const TextStyle(color: Colors.white70)),
            const SizedBox(height: 16),
            ElevatedButton(
              onPressed: _loadData,
              child: const Text('Thử lại'),
            ),
          ],
        ),
      );
    }

    return SingleChildScrollView(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Tổng Quan Hệ Thống',
            style: TextStyle(
              fontSize: 28,
              fontWeight: FontWeight.bold,
              color: Colors.white,
            ),
          ),
          const SizedBox(height: 24),

          LayoutBuilder(
            builder: (context, constraints) {
              final isWide = constraints.maxWidth > 800;
              return Flex(
                direction: isWide ? Axis.horizontal : Axis.vertical,
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Expanded(
                    flex: isWide ? 1 : 0,
                    child: Padding(
                      padding: EdgeInsets.only(
                          bottom: isWide ? 0 : 16, right: isWide ? 16 : 0),
                      child: StatCard(
                        label: 'Người Dùng',
                        value: '${_stats?.users ?? 0}',
                        icon: Icons.people_alt,
                        gradientColors: const [Colors.blue, Colors.blueAccent],
                      ),
                    ),
                  ),
                  Expanded(
                    flex: isWide ? 1 : 0,
                    child: Padding(
                      padding: EdgeInsets.only(
                          bottom: isWide ? 0 : 16, right: isWide ? 16 : 0),
                      child: StatCard(
                        label: 'Phiếu Khám',
                        value: '${_stats?.reports ?? 0}',
                        icon: Icons.description,
                        gradientColors: const [
                          Colors.green,
                          Colors.greenAccent
                        ],
                      ),
                    ),
                  ),
                  Expanded(
                    flex: isWide ? 1 : 0,
                    child: StatCard(
                      label: 'Datasets',
                      value: '${_stats?.datasets ?? 0}',
                      icon: Icons.dataset,
                      gradientColors: const [
                        Colors.orange,
                        Colors.orangeAccent
                      ],
                    ),
                  ),
                ],
              );
            },
          ),

          const SizedBox(height: 32),
          LayoutBuilder(
            builder: (context, constraints) {
              final isWide = constraints.maxWidth > 900;
              return Flex(
                direction: isWide ? Axis.horizontal : Axis.vertical,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    flex: isWide ? 1 : 0,
                    child: GlassCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Padding(
                            padding: EdgeInsets.all(16.0),
                            child: Row(
                              children: [
                                Icon(Icons.emoji_events,
                                    color: Colors.amber, size: 20),
                                SizedBox(width: 8),
                                Text(
                                  'Top Đóng Góp Dataset',
                                  style: TextStyle(
                                    color: AppTheme.primary,
                                    fontWeight: FontWeight.bold,
                                    fontSize: 16,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const Divider(color: Colors.white10),
                          if (_topContributors.isEmpty)
                            const Padding(
                              padding: EdgeInsets.all(24.0),
                              child: Center(
                                  child: Text('Chưa có dữ liệu',
                                      style: TextStyle(color: Colors.white54))),
                            )
                          else
                            ListView.separated(
                              shrinkWrap: true,
                              physics: const NeverScrollableScrollPhysics(),
                              itemCount: _topContributors.length,
                              separatorBuilder: (c, i) => const Divider(
                                  color: Colors.white10, height: 1),
                              itemBuilder: (context, index) {
                                final item = _topContributors[index];
                                return ListTile(
                                  leading: CircleAvatar(
                                    backgroundColor:
                                        AppTheme.primary.withValues(alpha: 0.2),
                                    child: Text('${index + 1}',
                                        style: const TextStyle(
                                            color: AppTheme.primary)),
                                  ),
                                  title: Text(item['full_name'] ?? 'Unknown',
                                      style:
                                          const TextStyle(color: Colors.white)),
                                  trailing: Chip(
                                    label: Text('${item['count']}',
                                        style: const TextStyle(
                                            color: Colors.white)),
                                    backgroundColor: AppTheme.primary,
                                  ),
                                );
                              },
                            ),
                        ],
                      ),
                    ),
                  ),

                  SizedBox(width: isWide ? 24 : 0, height: isWide ? 0 : 24),
                  Expanded(
                    flex: isWide ? 1 : 0,
                    child: GlassCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Padding(
                            padding: EdgeInsets.all(16.0),
                            child: Row(
                              children: [
                                Icon(Icons.analytics,
                                    color: Colors.blue, size: 20),
                                SizedBox(width: 8),
                                Text(
                                  'Top Hoạt Động (Reports)',
                                  style: TextStyle(
                                    color: Colors.blue,
                                    fontWeight: FontWeight.bold,
                                    fontSize: 16,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const Divider(color: Colors.white10),
                          if (_topReporters.isEmpty)
                            const Padding(
                              padding: EdgeInsets.all(24.0),
                              child: Center(
                                  child: Text('Chưa có dữ liệu',
                                      style: TextStyle(color: Colors.white54))),
                            )
                          else
                            ListView.separated(
                              shrinkWrap: true,
                              physics: const NeverScrollableScrollPhysics(),
                              itemCount: _topReporters.length,
                              separatorBuilder: (c, i) => const Divider(
                                  color: Colors.white10, height: 1),
                              itemBuilder: (context, index) {
                                final item = _topReporters[index];
                                return ListTile(
                                  leading: CircleAvatar(
                                    backgroundColor:
                                        Colors.blue.withValues(alpha: 0.2),
                                    child: Text('${index + 1}',
                                        style: const TextStyle(
                                            color: Colors.blue)),
                                  ),
                                  title: Text(item['full_name'] ?? 'Unknown',
                                      style:
                                          const TextStyle(color: Colors.white)),
                                  trailing: Chip(
                                    label: Text('${item['count']}',
                                        style: const TextStyle(
                                            color: Colors.white)),
                                    backgroundColor: Colors.blue,
                                  ),
                                );
                              },
                            ),
                        ],
                      ),
                    ),
                  ),
                ],
              );
            },
          ),
        ],
      ),
    );
  }
}

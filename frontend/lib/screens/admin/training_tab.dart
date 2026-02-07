import 'dart:async';
import 'package:flutter/material.dart';
import '../../core/api_client.dart';
import '../../models/training_state.dart';
import '../../core/app_theme.dart';
import '../../widgets/glass_card.dart';

class TrainingTab extends StatefulWidget {
  const TrainingTab({super.key});

  @override
  State<TrainingTab> createState() => _TrainingTabState();
}

class _TrainingTabState extends State<TrainingTab> {
  final ApiClient _apiClient = ApiClient();
  final ScrollController _logScrollController = ScrollController();

  TrainingState? _state;
  bool _isLoading = true;
  String? _error;
  Timer? _pollTimer;
  bool _isStarting = false;

  @override
  void initState() {
    super.initState();
    _loadStatus();
    _startPolling();
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    _logScrollController.dispose();
    super.dispose();
  }

  void _startPolling() {
    _pollTimer?.cancel();
    _pollTimer = Timer.periodic(const Duration(seconds: 2), (timer) {
      if (mounted) _loadStatus(silent: true);
    });
  }

  Future<void> _loadStatus({bool silent = false}) async {
    try {
      final state = await _apiClient.getTrainingStatus();
      if (mounted) {
        setState(() {
          _state = state;
          if (!silent) _isLoading = false;
        });
        if (state.logs.isNotEmpty) {
          WidgetsBinding.instance.addPostFrameCallback((_) {
            if (mounted && _logScrollController.hasClients) {
              _logScrollController.animateTo(
                _logScrollController.position.maxScrollExtent,
                duration: const Duration(milliseconds: 300),
                curve: Curves.easeOut,
              );
            }
          });
        }
      }
    } catch (e) {
      if (mounted && !silent) {
        setState(() {
          _error = e.toString();
          _isLoading = false;
        });
      }
    }
  }

  Future<void> _startTraining() async {
    if (_isStarting) return;
    setState(() => _isStarting = true);
    try {
      final result = await _apiClient.startTraining();

      if (mounted) {
        if (result['status'] == 'success') {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
                content: Text('Đã bắt đầu huấn luyện'),
                backgroundColor: Colors.green),
          );
          _loadStatus();
        } else {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
                content: Text('Lỗi: ${result['message']}'),
                backgroundColor: Colors.red),
          );
        }
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
              content: Text('Lỗi kết nối: $e'), backgroundColor: Colors.red),
        );
      }
    } finally {
      if (mounted) {
        setState(() => _isStarting = false);
      }
    }
  }

  Future<void> _stopTraining() async {
    if (_isStarting) return;
    setState(() => _isStarting = true);
    try {
      final result = await _apiClient.stopTraining();
      if (mounted) {
        if (result['status'] == 'success') {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
                content: Text('Đã gửi yêu cầu dừng huấn luyện'),
                backgroundColor: Colors.orange),
          );
          _loadStatus();
        } else {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
                content: Text('Lỗi: ${result['message']}'),
                backgroundColor: Colors.red),
          );
        }
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Lỗi: $e'), backgroundColor: Colors.red),
        );
      }
    } finally {
      if (mounted) {
        setState(() => _isStarting = false);
      }
    }
  }

  Color _getStatusColor(String status) {
    switch (status.toLowerCase()) {
      case 'training':
        return Colors.orange;
      case 'completed':
        return Colors.green;
      case 'failed':
        return Colors.red;
      default:
        return Colors.grey;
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
                onPressed: () => _loadStatus(), child: const Text('Thử lại')),
          ],
        ),
      );
    }

    final isTraining = _state?.status.toLowerCase() == 'training';

    return SingleChildScrollView(
      key: const PageStorageKey('TrainingTabScroll'),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Trung Tâm Huấn Luyện AI',
            style: TextStyle(
              fontSize: 28,
              fontWeight: FontWeight.bold,
              color: Colors.white,
            ),
          ),
          const SizedBox(height: 24),
          LayoutBuilder(
            builder: (context, constraints) {
              if (constraints.maxWidth > 900) {
                return Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(flex: 2, child: _buildLogsPanel()),
                    const SizedBox(width: 24),
                    Expanded(flex: 1, child: _buildControlPanel(isTraining)),
                  ],
                );
              } else {
                return Column(
                  children: [
                    _buildLogsPanel(),
                    const SizedBox(height: 24),
                    _buildControlPanel(isTraining),
                  ],
                );
              }
            },
          ),
        ],
      ),
    );
  }

  Widget _buildLogsPanel() {
    final status = _state?.status ?? 'idle';
    return GlassCard(
      key: const ValueKey('LogsPanel'),
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(16.0),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Row(
                  children: [
                    Icon(Icons.terminal, color: Colors.white70),
                    SizedBox(width: 8),
                    Text('Trạng Thái & Logs',
                        style: TextStyle(
                            color: Colors.white, fontWeight: FontWeight.bold)),
                  ],
                ),
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
                  decoration: BoxDecoration(
                    color: _getStatusColor(status).withValues(alpha: 0.2),
                    border: Border.all(color: _getStatusColor(status)),
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: Text(
                    status.toUpperCase(),
                    style: TextStyle(
                        color: _getStatusColor(status),
                        fontWeight: FontWeight.bold,
                        fontSize: 12),
                  ),
                ),
              ],
            ),
          ),
          const Divider(height: 1, color: Colors.white10),
          Container(
            height: 400,
            width: double.infinity,
            color: const Color(0xFF0F172A),
            child: ListView.builder(
              controller: _logScrollController,
              padding: const EdgeInsets.all(16),
              itemCount: (_state?.logs.length ?? 0) + 1,
              itemBuilder: (context, index) {
                if (index == (_state?.logs.length ?? 0)) {
                  return const Padding(
                    padding: EdgeInsets.only(top: 8.0),
                    child: Text('> ...',
                        style: TextStyle(
                            color: Colors.white54, fontFamily: 'monospace')),
                  );
                }
                return Padding(
                  padding: const EdgeInsets.only(bottom: 4.0),
                  child: Text(
                    '> ${_state!.logs[index]}',
                    style: const TextStyle(
                        color: Colors.greenAccent,
                        fontFamily: 'monospace',
                        fontSize: 13),
                  ),
                );
              },
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildControlPanel(bool isTraining) {
    return GlassCard(
      key: const ValueKey('ControlPanel'),
      child: Padding(
        padding: const EdgeInsets.all(24.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Bảng Điều Khiển',
                style: TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.bold,
                    fontSize: 18)),
            const SizedBox(height: 24),
            SizedBox(
              width: double.infinity,
              height: 50,
              child: ElevatedButton.icon(
                icon: _isStarting
                    ? const SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(
                            color: Colors.white, strokeWidth: 2))
                    : const Icon(Icons.play_arrow),
                label: Text(
                    _isStarting ? 'Đang khởi động...' : 'Bắt Đầu Huấn Luyện',
                    style: const TextStyle(fontSize: 16)),
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppTheme.primary,
                  foregroundColor: Colors.white,
                  disabledBackgroundColor: Colors.grey,
                  elevation: 4,
                  shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8)),
                ),
                onPressed: (isTraining || _isStarting) ? null : _startTraining,
              ),
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              height: 50,
              child: OutlinedButton.icon(
                icon: const Icon(Icons.stop_circle_outlined),
                label: const Text('Dừng Huấn Luyện',
                    style: TextStyle(fontSize: 16)),
                style: OutlinedButton.styleFrom(
                  foregroundColor: isTraining ? Colors.redAccent : Colors.grey,
                  side: BorderSide(
                      color: isTraining
                          ? Colors.redAccent
                          : Colors.white.withValues(alpha: 0.1),
                      width: 2),
                  backgroundColor: isTraining
                      ? Colors.red.withValues(alpha: 0.1)
                      : Colors.transparent,
                  shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8)),
                ),
                onPressed: (isTraining && !_isStarting) ? _stopTraining : null,
              ),
            ),

            const SizedBox(height: 24),
            const Divider(color: Colors.white10),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: AppTheme.primary.withValues(alpha: 0.1),
                borderRadius: BorderRadius.circular(8),
                border: Border.all(color: Colors.blue.withValues(alpha: 0.3)),
              ),
              child: Row(
                children: [
                  Icon(Icons.info_outline, color: Colors.blue[300], size: 20),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      'Mô hình sẽ được huấn luyện dựa trên cấu hình trong phần Cài Đặt.',
                      style: TextStyle(color: Colors.blue[100], fontSize: 13),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

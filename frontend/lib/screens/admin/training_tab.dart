import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/api_client.dart';
import '../../core/app_theme.dart';
import '../../models/training_state.dart';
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
  Timer? _streamReconnectTimer;
  StreamSubscription<TrainingState>? _streamSubscription;
  bool _isStarting = false;
  bool _streamConnected = false;

  @override
  void initState() {
    super.initState();
    _loadStatus();
    _connectStatusStream();
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    _streamReconnectTimer?.cancel();
    _streamSubscription?.cancel();
    _logScrollController.dispose();
    super.dispose();
  }

  void _scheduleReconnect() {
    _streamReconnectTimer?.cancel();
    _streamReconnectTimer = Timer(const Duration(seconds: 5), () {
      if (mounted) {
        _connectStatusStream();
      }
    });
  }

  void _stopPolling() {
    _pollTimer?.cancel();
    _pollTimer = null;
  }

  void _startPolling() {
    if (_pollTimer != null) return;
    _pollTimer = Timer.periodic(const Duration(seconds: 3), (timer) {
      if (mounted) _loadStatus(silent: true);
    });
  }

  void _connectStatusStream() {
    _streamSubscription?.cancel();
    _streamSubscription = _apiClient.streamTrainingStatus().listen(
      (state) {
        _streamConnected = true;
        _stopPolling();
        _applyState(state, silent: true);
      },
      onError: (_) {
        _streamConnected = false;
        _startPolling();
        _scheduleReconnect();
      },
      onDone: () {
        _streamConnected = false;
        _startPolling();
        _scheduleReconnect();
      },
      cancelOnError: false,
    );
  }

  void _applyState(TrainingState state, {bool silent = false}) {
    if (!mounted) return;
    setState(() {
      _state = state;
      if (!silent) _isLoading = false;
      _error = null;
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

  Future<void> _loadStatus({bool silent = false}) async {
    try {
      final state = await _apiClient.getTrainingStatus();
      _applyState(state, silent: silent);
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
      if (!mounted) return;
      if (result['status'] == 'success') {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Đã bắt đầu huấn luyện'),
            backgroundColor: Colors.green,
          ),
        );
        _loadStatus();
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Lỗi: ${result['message']}'),
            backgroundColor: Colors.red,
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Lỗi kết nối: $e'),
            backgroundColor: Colors.red,
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _isStarting = false);
    }
  }

  Future<void> _stopTraining() async {
    if (_isStarting) return;
    setState(() => _isStarting = true);
    try {
      final result = await _apiClient.stopTraining();
      if (!mounted) return;
      if (result['status'] == 'success') {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Đã gửi yêu cầu dừng huấn luyện'),
            backgroundColor: Colors.orange,
          ),
        );
        _loadStatus();
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Lỗi: ${result['message']}'),
            backgroundColor: Colors.red,
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Lỗi: $e'), backgroundColor: Colors.red),
        );
      }
    } finally {
      if (mounted) setState(() => _isStarting = false);
    }
  }

  Color _getStatusColor(String status) {
    switch (status.toLowerCase()) {
      case 'queued':
        return Colors.lightBlueAccent;
      case 'running':
      case 'cancel_requested':
        return Colors.orange;
      case 'completed':
        return Colors.green;
      case 'canceled':
        return Colors.blueGrey;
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
            const SizedBox(height: 16),
            ElevatedButton(
              onPressed: () => _loadStatus(),
              child: const Text('Thử lại'),
            ),
          ],
        ),
      );
    }

    final state = _state!;
    final isTraining = state.isTraining;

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
          const SizedBox(height: 16),
          if (!_streamConnected)
            const Text(
              'Đang dùng polling fallback do stream chưa kết nối.',
              style: TextStyle(color: Colors.white54),
            ),
          if (!_streamConnected) const SizedBox(height: 24),
          _buildHealthBanner(state),
          const SizedBox(height: 24),
          _buildSummaryGrid(state),
          const SizedBox(height: 24),
          _buildObservabilityGrid(state),
          const SizedBox(height: 24),
          LayoutBuilder(
            builder: (context, constraints) {
              if (constraints.maxWidth > 900) {
                return Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(flex: 2, child: _buildLogsPanel(state)),
                    const SizedBox(width: 24),
                    Expanded(
                      flex: 1,
                      child: _buildControlPanel(isTraining, state),
                    ),
                  ],
                );
              }
              return Column(
                children: [
                  _buildLogsPanel(state),
                  const SizedBox(height: 24),
                  _buildControlPanel(isTraining, state),
                ],
              );
            },
          ),
        ],
      ),
    );
  }

  Widget _buildHealthBanner(TrainingState state) {
    final color = state.modelReady ? Colors.green : Colors.orangeAccent;
    final title = state.modelReady
        ? 'Model inference đã sẵn sàng'
        : 'Model inference chưa sẵn sàng';
    final subtitle = state.modelReady
        ? (state.modelPath ?? 'Đã tải model thành công')
        : (state.modelError ?? 'Backend chưa nạp được model production.');

    return GlassCard(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            state.modelReady ? Icons.verified : Icons.warning_amber_rounded,
            color: color,
            size: 28,
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: const TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.bold,
                    fontSize: 16,
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  subtitle,
                  style: const TextStyle(color: Colors.white70, fontSize: 13),
                ),
                if (state.qualityGate != null) ...[
                  const SizedBox(height: 8),
                  Text(
                    'Quality gate: conf >= ${state.qualityGate!['confidence_threshold']}, margin >= ${state.qualityGate!['margin_threshold']}, edge >= ${state.qualityGate!['min_edge_score']}',
                    style: const TextStyle(color: Colors.white54, fontSize: 12),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSummaryGrid(TrainingState state) {
    final cards = <Widget>[
      _buildMetricCard(
        'Holdout Split',
        state.primarySplit.toUpperCase(),
        Icons.rule_folder_outlined,
      ),
      _buildMetricCard(
        'Candidate Macro F1',
        state.candidateMacroF1 != null
            ? state.candidateMacroF1!.toStringAsFixed(4)
            : 'N/A',
        Icons.analytics_outlined,
      ),
      _buildMetricCard(
        'Candidate Accuracy',
        state.candidateAccuracy != null
            ? state.candidateAccuracy!.toStringAsFixed(4)
            : 'N/A',
        Icons.track_changes_outlined,
      ),
      _buildMetricCard(
        'Promotion',
        state.hasReport ? (state.promoted ? 'Promoted' : 'Rejected') : 'N/A',
        state.promoted ? Icons.arrow_circle_up : Icons.pause_circle_outline,
      ),
      _buildMetricCard(
        'Classes',
        state.classCount?.toString() ?? 'N/A',
        Icons.category_outlined,
      ),
      _buildMetricCard(
        'Unique Images',
        state.uniqueImages?.toString() ?? 'N/A',
        Icons.image_outlined,
      ),
      _buildMetricCard(
        'Duplicates',
        state.duplicateGroups?.toString() ?? 'N/A',
        Icons.copy_all_outlined,
      ),
      _buildMetricCard(
        'Broken Files',
        state.brokenFiles?.toString() ?? 'N/A',
        Icons.broken_image_outlined,
      ),
      _buildMetricCard(
        'Pending Contributions',
        state.pendingContributions?.toString() ?? '0',
        Icons.rate_review_outlined,
      ),
      _buildMetricCard(
        'Pending Feedbacks',
        state.pendingFeedbacks?.toString() ?? '0',
        Icons.fact_check_outlined,
      ),
    ];

    return Wrap(
      spacing: 16,
      runSpacing: 16,
      children: cards
          .map((card) => SizedBox(width: 240, child: card))
          .toList(growable: false),
    );
  }

  Widget _buildObservabilityGrid(TrainingState state) {
    final cards = <Widget>[
      _buildMetricCard(
        'Predict P95',
        state.predictP95Ms != null ? '${state.predictP95Ms!.toStringAsFixed(0)} ms' : 'N/A',
        Icons.speed_outlined,
      ),
      _buildMetricCard(
        'YOLO P95',
        state.yoloP95Ms != null ? '${state.yoloP95Ms!.toStringAsFixed(0)} ms' : 'N/A',
        Icons.bolt_outlined,
      ),
      _buildMetricCard(
        'Predict Review Rate',
        state.predictReviewRate != null
            ? '${(state.predictReviewRate! * 100).toStringAsFixed(1)}%'
            : 'N/A',
        Icons.rule_outlined,
      ),
      _buildMetricCard(
        'Chat P95',
        state.chatP95Ms != null ? '${state.chatP95Ms!.toStringAsFixed(0)} ms' : 'N/A',
        Icons.chat_bubble_outline,
      ),
      _buildMetricCard(
        'Gemini Tokens',
        state.geminiTotalTokens.toString(),
        Icons.token_outlined,
      ),
      _buildMetricCard(
        'Queue Lag',
        state.queueLagMs != null ? '${state.queueLagMs} ms' : 'N/A',
        Icons.schedule_outlined,
      ),
    ];

    return Wrap(
      spacing: 16,
      runSpacing: 16,
      children: cards
          .map((card) => SizedBox(width: 240, child: card))
          .toList(growable: false),
    );
  }

  Widget _buildMetricCard(String title, String value, IconData icon) {
    return GlassCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: AppTheme.primary),
          const SizedBox(height: 12),
          Text(title, style: const TextStyle(color: Colors.white70)),
          const SizedBox(height: 6),
          Text(
            value,
            style: const TextStyle(
              color: Colors.white,
              fontSize: 20,
              fontWeight: FontWeight.bold,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildLogsPanel(TrainingState state) {
    final status = state.status;
    return GlassCard(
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
                    Text(
                      'Trạng Thái, Audit & Logs',
                      style: TextStyle(
                        color: Colors.white,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ],
                ),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 4,
                  ),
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
                      fontSize: 12,
                    ),
                  ),
                ),
              ],
            ),
          ),
          if (state.promotionReason != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
              child: Align(
                alignment: Alignment.centerLeft,
                child: Text(
                  'Kết luận gần nhất: ${state.promotionReason}',
                  style: const TextStyle(color: Colors.white70, fontSize: 13),
                ),
              ),
            ),
          const Divider(height: 1, color: Colors.white10),
          Container(
            height: 420,
            width: double.infinity,
            color: const Color(0xFF0F172A),
            child: ListView.builder(
              controller: _logScrollController,
              padding: const EdgeInsets.all(16),
              itemCount: state.logs.length + 1,
              itemBuilder: (context, index) {
                if (index == state.logs.length) {
                  return const Padding(
                    padding: EdgeInsets.only(top: 8.0),
                    child: Text(
                      '> ...',
                      style: TextStyle(
                        color: Colors.white54,
                        fontFamily: 'monospace',
                      ),
                    ),
                  );
                }
                return Padding(
                  padding: const EdgeInsets.only(bottom: 4.0),
                  child: Text(
                    '> ${state.logs[index]}',
                    style: const TextStyle(
                      color: Colors.greenAccent,
                      fontFamily: 'monospace',
                      fontSize: 13,
                    ),
                  ),
                );
              },
            ),
          ),
          if (state.recentRuntimeEvents.isNotEmpty) ...[
            const Divider(height: 1, color: Colors.white10),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(16),
              color: const Color(0xFF111827),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Runtime Events',
                    style: TextStyle(
                      color: Colors.white,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 12),
                  ...state.recentRuntimeEvents.take(8).map((event) {
                    final details = <String>[
                      if (event['route'] != null) 'route=${event['route']}',
                      if (event['decision'] != null) 'decision=${event['decision']}',
                      if (event['review_reason'] != null) 'reason=${event['review_reason']}',
                      if (event['latency_ms'] != null) 'latency=${event['latency_ms']}ms',
                      if (event['queue_lag_ms'] != null) 'queue=${event['queue_lag_ms']}ms',
                    ];
                    return Padding(
                      padding: const EdgeInsets.only(bottom: 6),
                      child: Text(
                        '[${event['event']}] ${details.join(' | ')}',
                        style: const TextStyle(
                          color: Colors.white70,
                          fontFamily: 'monospace',
                          fontSize: 12,
                        ),
                      ),
                    );
                  }),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildControlPanel(bool isTraining, TrainingState state) {
    return GlassCard(
      child: Padding(
        padding: const EdgeInsets.all(24.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Bảng Điều Khiển',
              style: TextStyle(
                color: Colors.white,
                fontWeight: FontWeight.bold,
                fontSize: 18,
              ),
            ),
            const SizedBox(height: 16),
            Text(
              state.runSummary ??
                  (state.reportGeneratedAt != null
                      ? 'Report gần nhất: ${state.reportGeneratedAt}'
                      : 'Chưa có training report nào được ghi nhận.'),
              style: const TextStyle(color: Colors.white70, fontSize: 13),
            ),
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
                          color: Colors.white,
                          strokeWidth: 2,
                        ),
                      )
                    : const Icon(Icons.play_arrow),
                label: Text(
                  _isStarting
                      ? 'Đang tạo run...'
                      : state.isQueued
                      ? 'Run Đang Chờ Worker'
                      : 'Bắt Đầu Huấn Luyện',
                  style: const TextStyle(fontSize: 16),
                ),
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppTheme.primary,
                  foregroundColor: Colors.white,
                  disabledBackgroundColor: Colors.grey,
                  elevation: 4,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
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
                label: const Text(
                  'Dừng Huấn Luyện',
                  style: TextStyle(fontSize: 16),
                ),
                style: OutlinedButton.styleFrom(
                  foregroundColor: isTraining ? Colors.redAccent : Colors.grey,
                  side: BorderSide(
                    color: isTraining
                        ? Colors.redAccent
                        : Colors.white.withValues(alpha: 0.1),
                    width: 2,
                  ),
                  backgroundColor: isTraining
                      ? Colors.red.withValues(alpha: 0.1)
                      : Colors.transparent,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
                onPressed: (isTraining && !_isStarting) ? _stopTraining : null,
              ),
            ),
            const Divider(color: Colors.white24, height: 32),
            _buildInfoLine(
              'Imbalance ratio',
              state.imbalanceRatio?.toStringAsFixed(2) ?? 'N/A',
            ),
            const SizedBox(height: 8),
            _buildInfoLine(
              'Next auto run',
              state.nextRunAt ?? (state.schedulerEnabled ? 'Đang đến hạn' : 'Disabled'),
            ),
            const SizedBox(height: 8),
            _buildInfoLine('Model path', state.modelPath ?? 'Chưa có'),
            const SizedBox(height: 8),
            _buildInfoLine(
              'Review rate',
              state.predictReviewRate != null
                  ? '${(state.predictReviewRate! * 100).toStringAsFixed(1)}%'
                  : 'N/A',
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildInfoLine(String label, String value) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SizedBox(
          width: 110,
          child: Text(label, style: const TextStyle(color: Colors.white54)),
        ),
        Expanded(
          child: Text(value, style: const TextStyle(color: Colors.white)),
        ),
      ],
    );
  }
}

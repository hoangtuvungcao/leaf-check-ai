import 'package:flutter/material.dart';
import '../../core/api_client.dart';
import '../../core/app_theme.dart';
import '../../widgets/glass_card.dart';

class SettingsTab extends StatefulWidget {
  const SettingsTab({super.key});

  @override
  State<SettingsTab> createState() => _SettingsTabState();
}

class _SettingsTabState extends State<SettingsTab> {
  final ApiClient _apiClient = ApiClient();
  bool _isLoading = true;
  bool _isSaving = false;
  String? _error;

  final _formKey = GlobalKey<FormState>();
  double _confidenceThreshold = 0.7;
  int _epochs = 10;
  int _batchSize = 16;
  int _trainingIntervalHours = 24;
  bool _autoTrainEnabled = false;

  @override
  void initState() {
    super.initState();
    _loadSettings();
  }

  Future<void> _loadSettings() async {
    try {
      final settings = await _apiClient.getSettings();
      if (mounted) {
        setState(() {
          _confidenceThreshold = (settings['confidence_threshold'] ?? 0.7)
              .toDouble();
          _epochs = settings['epochs'] ?? 10;
          _batchSize = settings['batch_size'] ?? 16;
          _trainingIntervalHours = settings['training_interval_hours'] ?? 24;
          _autoTrainEnabled = settings['auto_train_enabled'] ?? false;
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

  Future<void> _saveSettings() async {
    if (!_formKey.currentState!.validate()) return;
    _formKey.currentState!.save();

    setState(() => _isSaving = true);

    try {
      await _apiClient.updateSettings(
        confidenceThreshold: _confidenceThreshold,
        autoTrainEnabled: _autoTrainEnabled,
        trainingIntervalHours: _trainingIntervalHours,
        epochs: _epochs,
        batchSize: _batchSize,
      );

      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Đã lưu cài đặt thành công'),
            backgroundColor: Colors.green,
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Lỗi khi lưu: $e'),
            backgroundColor: Colors.red,
          ),
        );
      }
    } finally {
      if (mounted) {
        setState(() => _isSaving = false);
      }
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
              onPressed: _loadSettings,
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
            'Cài Đặt Hệ Thống',
            style: TextStyle(
              fontSize: 28,
              fontWeight: FontWeight.bold,
              color: Colors.white,
            ),
          ),
          const SizedBox(height: 24),
          GlassCard(
            child: Padding(
              padding: const EdgeInsets.all(24.0),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _buildTwoColumnRow(
                      context,
                      _buildSliderField(
                        label: 'Ngưỡng Tin Cậy (Confidence Threshold)',
                        value: _confidenceThreshold,
                        min: 0.1,
                        max: 1.0,
                        divisions: 90,
                        onChanged: (v) =>
                            setState(() => _confidenceThreshold = v),
                        helperText:
                            'Được backend dùng trực tiếp ở luồng nhận diện thật để quyết định trả về bệnh hay chuyển sang trạng thái chưa xác định.',
                      ),
                      _buildNumberField(
                        label: 'Epochs (Số vòng lặp)',
                        initialValue: _epochs,
                        onSaved: (v) => _epochs = int.parse(v!),
                      ),
                    ),

                    const SizedBox(height: 24),
                    _buildTwoColumnRow(
                      context,
                      _buildNumberField(
                        label: 'Batch Size',
                        initialValue: _batchSize,
                        onSaved: (v) => _batchSize = int.parse(v!),
                      ),
                      _buildNumberField(
                        label: 'Chu Kỳ Auto-Train (Giờ)',
                        initialValue: _trainingIntervalHours,
                        onSaved: (v) => _trainingIntervalHours = int.parse(v!),
                        helperText:
                            'Khi bật auto-train, training worker sẽ tạo run mới theo đúng chu kỳ này.',
                      ),
                    ),

                    const SizedBox(height: 24),
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text(
                        'Kích hoạt Tự Động Huấn Luyện',
                        style: TextStyle(
                          color: Colors.white,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      subtitle: const Text(
                        'Web/API sẽ đọc cài đặt này de xac dinh co duoc tao auto training run hay khong; worker se la process thuc thi run.',
                        style: TextStyle(color: Colors.white54),
                      ),
                      value: _autoTrainEnabled,
                      activeTrackColor: AppTheme.primary.withValues(alpha: 0.5),
                      activeThumbColor: AppTheme.primary,
                      onChanged: (v) => setState(() => _autoTrainEnabled = v),
                    ),

                    const Divider(color: Colors.white24, height: 48),
                    Align(
                      alignment: Alignment.centerRight,
                      child: SizedBox(
                        width: 200,
                        height: 50,
                        child: ElevatedButton(
                          onPressed: _isSaving ? null : _saveSettings,
                          style: ElevatedButton.styleFrom(
                            backgroundColor: Colors.green,
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(10),
                            ),
                          ),
                          child: _isSaving
                              ? const CircularProgressIndicator(
                                  color: Colors.white,
                                )
                              : const Row(
                                  mainAxisAlignment: MainAxisAlignment.center,
                                  children: [
                                    Icon(Icons.save, color: Colors.white),
                                    SizedBox(width: 8),
                                    Text(
                                      'Lưu Cài Đặt',
                                      style: TextStyle(
                                        fontSize: 16,
                                        color: Colors.white,
                                      ),
                                    ),
                                  ],
                                ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildTwoColumnRow(BuildContext context, Widget left, Widget right) {
    return LayoutBuilder(
      builder: (context, constraints) {
        if (constraints.maxWidth > 600) {
          return Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(child: left),
              const SizedBox(width: 24),
              Expanded(child: right),
            ],
          );
        } else {
          return Column(children: [left, const SizedBox(height: 16), right]);
        }
      },
    );
  }

  Widget _buildSliderField({
    required String label,
    required double value,
    required double min,
    required double max,
    required int divisions,
    required Function(double) onChanged,
    String? helperText,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Flexible(
              child: Text(
                label,
                style: const TextStyle(
                  color: Colors.white,
                  fontWeight: FontWeight.bold,
                ),
              ),
            ),
            const SizedBox(width: 8),
            Text(
              value.toStringAsFixed(2),
              style: const TextStyle(
                color: AppTheme.primary,
                fontWeight: FontWeight.bold,
              ),
            ),
          ],
        ),
        Slider(
          value: value,
          min: min,
          max: max,
          divisions: divisions,
          activeColor: AppTheme.primary,
          inactiveColor: Colors.white10,
          onChanged: onChanged,
        ),
        if (helperText != null)
          Text(
            helperText,
            style: const TextStyle(color: Colors.white54, fontSize: 12),
          ),
      ],
    );
  }

  Widget _buildNumberField({
    required String label,
    required int initialValue,
    required FormFieldSetter<String> onSaved,
    String? helperText,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: const TextStyle(
            color: Colors.white,
            fontWeight: FontWeight.bold,
          ),
        ),
        const SizedBox(height: 8),
        TextFormField(
          initialValue: initialValue.toString(),
          style: const TextStyle(color: Colors.white),
          keyboardType: TextInputType.number,
          decoration: InputDecoration(
            filled: true,
            fillColor: Colors.white.withValues(alpha: 0.05),
            border: OutlineInputBorder(
              borderRadius: BorderRadius.circular(10),
              borderSide: BorderSide.none,
            ),
            contentPadding: const EdgeInsets.symmetric(
              horizontal: 16,
              vertical: 16,
            ),
          ),
          onSaved: onSaved,
          validator: (v) {
            if (v == null || v.isEmpty) return 'Vui lòng nhập giá trị';
            if (int.tryParse(v) == null) return 'Phải là số nguyên';
            if (int.parse(v) <= 0) return 'Giá trị phải lớn hơn 0';
            return null;
          },
        ),
        if (helperText != null) ...[
          const SizedBox(height: 8),
          Text(
            helperText,
            style: const TextStyle(color: Colors.white54, fontSize: 12),
          ),
        ],
      ],
    );
  }
}

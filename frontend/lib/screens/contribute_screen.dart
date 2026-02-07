import 'dart:io';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../core/api_client.dart';
import '../core/app_theme.dart';
import '../widgets/glass_card.dart';
import '../widgets/gradient_background.dart';
import '../widgets/disease_selection_dialog.dart';

class ContributeScreen extends StatefulWidget {
  const ContributeScreen({super.key});

  @override
  State<ContributeScreen> createState() => _ContributeScreenState();
}

class _ContributeScreenState extends State<ContributeScreen> {
  final ApiClient _apiClient = ApiClient();
  final ImagePicker _picker = ImagePicker();
  final _formKey = GlobalKey<FormState>();

  XFile? _selectedImage;
  final TextEditingController _plantNameController = TextEditingController();
  final TextEditingController _diseaseNameController = TextEditingController();
  bool _isSubmitting = false;
  List<String> _plants = [];
  List<String> _diseases = [];

  @override
  void initState() {
    super.initState();
    _fetchMetadata();
  }

  Future<void> _fetchMetadata() async {
    try {
      final metadata = await _apiClient.getMetadata();
      if (mounted) {
        setState(() {
          _plants = metadata['plants'] ?? [];
          _diseases = metadata['diseases'] ?? [];
        });
      }
    } catch (e) {
      print('Error fetching metadata: $e');
    }
  }

  Future<void> _pickImage(ImageSource source) async {
    try {
      final XFile? image = await _picker.pickImage(source: source);
      if (image != null) {
        setState(() {
          _selectedImage = image;
        });
      }
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Lỗi chọn ảnh: $e')),
      );
    }
  }

  void _showImageSourceDialog() {
    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (context) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              ListTile(
                title: const Text(
                  "Chụp ảnh",
                  style: TextStyle(color: Colors.black87),
                ),
                onTap: () {
                  Navigator.pop(context);
                  _pickImage(ImageSource.camera);
                },
              ),
              ListTile(
                title: const Text(
                  "Chọn từ thư viện",
                  style: TextStyle(color: Colors.black87),
                ),
                onTap: () {
                  Navigator.pop(context);
                  _pickImage(ImageSource.gallery);
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _submitContribution() async {
    if (!_formKey.currentState!.validate()) return;
    if (_selectedImage == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Vui lòng chọn ảnh!')),
      );
      return;
    }

    setState(() => _isSubmitting = true);

    try {
      await _apiClient.contributeData(
        image: _selectedImage!,
        plantName: _plantNameController.text.trim(),
        diseaseName: _diseaseNameController.text.trim(),
      );

      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
              content: Text('Đóng góp thành công! Cảm ơn bạn.'),
              backgroundColor: AppTheme.success),
        );
        setState(() {
          _selectedImage = null;
          _plantNameController.clear();
          _diseaseNameController.clear();
        });
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
              content: Text('Lỗi gửi đóng góp: $e'),
              backgroundColor: AppTheme.danger),
        );
      }
    } finally {
      if (mounted) setState(() => _isSubmitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text("Đóng Góp Dữ Liệu"),
        leading: const BackButton(color: Colors.white),
      ),
      body: GradientBackground(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 800),
              child: GlassCard(
                child: Padding(
                  padding: const EdgeInsets.all(16.0),
                  child: Form(
                    key: _formKey,
                    child: Column(
                      children: [
                        Container(
                          padding: const EdgeInsets.symmetric(vertical: 16),
                          width: double.infinity,
                          decoration: BoxDecoration(
                            color: AppTheme.success,
                            borderRadius: BorderRadius.circular(16),
                          ),
                          child: Column(
                            children: [
                              Image.asset(
                                'logo.png',
                                height: 70,
                                errorBuilder: (context, error, stackTrace) =>
                                    const SizedBox(height: 70),
                              ),
                              const SizedBox(height: 12),
                              const Text(
                                "Đóng Góp Dữ Liệu",
                                style: TextStyle(
                                    fontSize: 24,
                                    fontWeight: FontWeight.bold,
                                    color: Colors.white),
                              ),
                              const Text(
                                "Giúp mở rộng cộng đồng và AI ngày càng thông minh hơn",
                                textAlign: TextAlign.center,
                                style: TextStyle(color: Colors.white70),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 24),
                        Container(
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: Colors.blue.withValues(alpha: 0.1),
                            borderRadius: BorderRadius.circular(8),
                            border: Border.all(
                                color: Colors.blue.withValues(alpha: 0.3)),
                          ),
                          child: const Row(
                            children: [
                              SizedBox(width: 8),
                              Expanded(
                                child: Text(
                                  "Dữ liệu bạn tải lên sẽ được tự động xử lý và thêm vào tập huấn luyện của AI mỗi 24 giờ.",
                                  style: TextStyle(color: Colors.white70),
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 32),
                        if (_selectedImage == null)
                          InkWell(
                            onTap: _showImageSourceDialog,
                            child: Container(
                              height: 250,
                              width: double.infinity,
                              decoration: BoxDecoration(
                                border: Border.all(
                                    color: AppTheme.success,
                                    width: 2,
                                    style: BorderStyle.solid),
                                borderRadius: BorderRadius.circular(16),
                                color: Colors.white.withValues(alpha: 0.05),
                              ),
                              child: const Column(
                                mainAxisAlignment: MainAxisAlignment.center,
                                children: [
                                  Text(
                                    "Nhấn để chụp ảnh hoặc tải lên",
                                    style: TextStyle(
                                        color: Colors.white70, fontSize: 18),
                                  ),
                                  SizedBox(height: 8),
                                  Text(
                                    "(Bấm vào vùng này)",
                                    style: TextStyle(
                                        color: Colors.white54, fontSize: 12),
                                  ),
                                ],
                              ),
                            ),
                          )
                        else
                          Center(
                            child: Container(
                              width: 400,
                              height: 400,
                              decoration: BoxDecoration(
                                border: Border.all(
                                    color: AppTheme.success
                                        .withValues(alpha: 0.5)),
                                borderRadius: BorderRadius.circular(16),
                              ),
                              child: Stack(
                                alignment: Alignment.center,
                                children: [
                                  ClipRRect(
                                    borderRadius: BorderRadius.circular(16),
                                    child: kIsWeb
                                        ? Image.network(
                                            _selectedImage!.path,
                                            width: 400,
                                            height: 400,
                                            fit: BoxFit.contain,
                                          )
                                        : Image.file(
                                            File(_selectedImage!.path),
                                            width: 400,
                                            height: 400,
                                            fit: BoxFit.contain,
                                          ),
                                  ),
                                  Positioned(
                                    top: 8,
                                    right: 8,
                                    child: TextButton(
                                      onPressed: () =>
                                          setState(() => _selectedImage = null),
                                      style: TextButton.styleFrom(
                                        backgroundColor: AppTheme.danger,
                                      ),
                                      child: const Text("Xóa ảnh",
                                          style:
                                              TextStyle(color: Colors.white)),
                                    ),
                                  )
                                ],
                              ),
                            ),
                          ),
                        const SizedBox(height: 24),
                        Row(
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  const Text("Tên Cây",
                                      style: TextStyle(
                                          color: Colors.white,
                                          fontWeight: FontWeight.bold)),
                                  const SizedBox(height: 8),
                                  TextFormField(
                                    controller: _plantNameController,
                                    readOnly: true,
                                    decoration: const InputDecoration(
                                      hintText: "VD: Cà chua...",
                                      suffixIcon: Icon(Icons.arrow_drop_down,
                                          color: Colors.white54),
                                    ),
                                    style: const TextStyle(color: Colors.white),
                                    onTap: () async {
                                      final result = await showDialog<String>(
                                        context: context,
                                        builder: (context) =>
                                            DiseaseSelectionDialog(
                                          diseases: _plants,
                                          initialSelection:
                                              _plantNameController.text,
                                        ),
                                      );
                                      if (result != null) {
                                        _plantNameController.text = result;
                                      }
                                    },
                                    validator: (v) =>
                                        v!.isEmpty ? "Nhập tên cây" : null,
                                  ),
                                ],
                              ),
                            ),
                            const SizedBox(width: 16),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  const Text("Tên Bệnh",
                                      style: TextStyle(
                                          color: Colors.white,
                                          fontWeight: FontWeight.bold)),
                                  const SizedBox(height: 8),
                                  TextFormField(
                                    controller: _diseaseNameController,
                                    readOnly: true,
                                    decoration: const InputDecoration(
                                      hintText: "VD: Đốm vòng...",
                                      suffixIcon: Icon(Icons.arrow_drop_down,
                                          color: Colors.white54),
                                    ),
                                    style: const TextStyle(color: Colors.white),
                                    onTap: () async {
                                      final result = await showDialog<String>(
                                        context: context,
                                        builder: (context) =>
                                            DiseaseSelectionDialog(
                                          diseases: _diseases,
                                          initialSelection:
                                              _diseaseNameController.text,
                                        ),
                                      );
                                      if (result != null) {
                                        _diseaseNameController.text = result;
                                      }
                                    },
                                    validator: (v) =>
                                        v!.isEmpty ? "Nhập tên bệnh" : null,
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 8),
                        const Align(
                          alignment: Alignment.centerRight,
                          child: Text('Nếu cây khỏe, nhập "Khỏe mạnh".',
                              style: TextStyle(
                                  color: Colors.white54, fontSize: 12)),
                        ),
                        const SizedBox(height: 32),
                        SizedBox(
                          width: double.infinity,
                          child: ElevatedButton(
                            onPressed:
                                _isSubmitting ? null : _submitContribution,
                            style: ElevatedButton.styleFrom(
                              backgroundColor: AppTheme.success,
                              padding: const EdgeInsets.symmetric(vertical: 16),
                            ),
                            child: _isSubmitting
                                ? const CircularProgressIndicator(
                                    color: Colors.white)
                                : const Text("Gửi Đóng Góp"),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

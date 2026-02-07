import 'dart:io';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/app_strings.dart';
import '../core/app_theme.dart';
import '../core/api_client.dart';
import '../widgets/glass_card.dart';
import '../widgets/gradient_background.dart';
import '../widgets/confidence_meter.dart';
import '../models/prediction_result.dart';
import '../widgets/home/hero_section.dart';
import '../widgets/home/about_section.dart';
import '../widgets/home/team_section.dart';
import '../widgets/home/photo_tips_section.dart';
import '../widgets/footer.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final ApiClient _apiClient = ApiClient();
  final ImagePicker _picker = ImagePicker();

  XFile? _selectedImageFile;
  File? _selectedImage;
  bool _isAnalyzing = false;
  PredictionResult? _result;

  Future<void> _pickImage(ImageSource source) async {
    try {
      final XFile? image = await _picker.pickImage(source: source);
      if (image != null) {
        setState(() {
          _selectedImageFile = image;
          _selectedImage = File(image.path);
          _result = null;
        });
      }
    } catch (e) {
      _showError('Lỗi khi chọn ảnh: $e');
    }
  }

  Future<void> _analyzeImage() async {
    if (_selectedImageFile == null) return;

    setState(() {
      _isAnalyzing = true;
    });

    try {
      final response = await _apiClient.predict(_selectedImageFile!);

      if (response.success && response.data != null) {
        setState(() {
          _result = response.data;
          _isAnalyzing = false;
        });
      } else {
        throw Exception(response.error ?? 'Lỗi không xác định');
      }
    } catch (e) {
      setState(() {
        _isAnalyzing = false;
      });
      _showError('Lỗi xử lý AI: $e');
    }
  }

  void _showError(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message),
        backgroundColor: AppTheme.danger,
      ),
    );
  }

  void _removeImage() {
    setState(() {
      _selectedImage = null;
      _selectedImageFile = null;
      _result = null;
    });
  }

  @override
  Widget build(BuildContext context) {
    final auth = Provider.of<AuthProvider>(context);

    return Scaffold(
      appBar: AppBar(
        title: ShaderMask(
          shaderCallback: (bounds) =>
              AppTheme.primaryGradient.createShader(bounds),
          child: const Text(
            '🌿 Leaf-Check AI',
            style: TextStyle(
              color: Colors.white,
              fontWeight: FontWeight.w800,
            ),
          ),
        ),
        actions: [
          if (MediaQuery.of(context).size.width > 600) ...[
            TextButton(
              onPressed: () {},
              child: const Text("Trang chủ",
                  style: TextStyle(
                      color: Colors.white, fontWeight: FontWeight.bold)),
            ),
            TextButton(
              onPressed: () => Navigator.pushNamed(context, '/history'),
              child:
                  const Text("Lịch sử", style: TextStyle(color: Colors.white)),
            ),
            TextButton(
              onPressed: () => Navigator.pushNamed(context, '/contribute'),
              child: const Text("Đóng góp",
                  style: TextStyle(
                      color: AppTheme.warning, fontWeight: FontWeight.bold)),
            ),
            const SizedBox(width: 16),
          ],
          PopupMenuButton<String>(
            icon: const Icon(Icons.account_circle),
            itemBuilder: (context) => <PopupMenuEntry<String>>[
              PopupMenuItem<String>(
                enabled: false,
                child: Text('👤 ${auth.user?.fullName ?? ''}'),
              ),
              const PopupMenuDivider(),
              if (MediaQuery.of(context).size.width <= 600) ...[
                const PopupMenuItem<String>(
                  value: 'home',
                  child: Text('Trang chủ'),
                ),
                const PopupMenuItem<String>(
                  value: 'history',
                  child: Text('Lịch sử'),
                ),
                const PopupMenuItem<String>(
                  value: 'contribute',
                  child: Text('Đóng góp'),
                ),
                const PopupMenuDivider(),
              ],
              if (auth.isAdmin)
                const PopupMenuItem<String>(
                  value: 'admin',
                  child: Text('Admin'),
                ),
              const PopupMenuItem<String>(
                value: 'logout',
                child: Text('Đăng xuất'),
              ),
            ],
            onSelected: (value) async {
              if (value == 'logout') {
                await auth.logout();
                if (!context.mounted) return;
                Navigator.of(context).pushReplacementNamed('/login');
              } else if (value == 'admin') {
                Navigator.of(context).pushNamed('/admin');
              } else if (value == 'history') {
                Navigator.pushNamed(context, '/history');
              } else if (value == 'contribute') {
                Navigator.pushNamed(context, '/contribute');
              }
            },
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: GradientBackground(
        child: SingleChildScrollView(
          child: Column(
            children: [
              Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  children: [
                    const HeroSection(),
                    const SizedBox(height: 32),
                    GlassCard(
                      child: Column(
                        children: [
                          if (_selectedImageFile == null)
                            _buildUploadArea()
                          else
                            _buildImagePreview(),
                          const SizedBox(height: 24),
                          if (_selectedImageFile != null)
                            SizedBox(
                              width: double.infinity,
                              child: ElevatedButton(
                                onPressed: _isAnalyzing ? null : _analyzeImage,
                                child: _isAnalyzing
                                    ? const SizedBox(
                                        height: 20,
                                        width: 20,
                                        child: CircularProgressIndicator(
                                          strokeWidth: 2,
                                          color: Colors.white,
                                        ),
                                      )
                                    : const Text(AppStrings.analyzeNow),
                              ),
                            ),
                        ],
                      ),
                    ),
                    if (_isAnalyzing) ...[
                      const SizedBox(height: 32),
                      GlassCard(
                        child: Column(
                          children: [
                            const CircularProgressIndicator(
                              color: AppTheme.primary,
                            ),
                            const SizedBox(height: 16),
                            Text(
                              AppStrings.analyzing,
                              style: Theme.of(context).textTheme.bodyLarge,
                            ),
                          ],
                        ),
                      ),
                    ],
                    if (_result != null) ...[
                      const SizedBox(height: 32),
                      _buildResults(),
                    ],
                    const AboutSection(),
                    const TeamSection(),
                    const PhotoTipsSection(),
                  ],
                ),
              ),
              const Footer(),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildUploadArea() {
    return InkWell(
      onTap: () => _showImageSourceDialog(),
      child: Container(
        height: 250,
        decoration: BoxDecoration(
          border: Border.all(
            color: AppTheme.textMuted,
            width: 2,
            style: BorderStyle.solid,
          ),
          borderRadius: BorderRadius.circular(16),
        ),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(
              Icons.camera_alt,
              size: 64,
              color: AppTheme.primary,
            ),
            const SizedBox(height: 16),
            Text(
              AppStrings.uploadImage,
              style: Theme.of(context).textTheme.titleLarge,
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 8),
            Text(
              AppStrings.uploadHint,
              style: Theme.of(context).textTheme.bodySmall,
              textAlign: TextAlign.center,
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildImagePreview() {
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 400, maxHeight: 400),
        child: AspectRatio(
          aspectRatio: 1,
          child: Container(
            decoration: BoxDecoration(
              border:
                  Border.all(color: AppTheme.textMuted.withValues(alpha: 0.3)),
              borderRadius: BorderRadius.circular(16),
            ),
            child: Stack(
              alignment: Alignment.center,
              children: [
                ClipRRect(
                  borderRadius: BorderRadius.circular(16),
                  child: kIsWeb
                      ? Image.network(
                          _selectedImageFile!.path,
                          width: double.infinity,
                          height: double.infinity,
                          fit: BoxFit.contain,
                          errorBuilder: (context, error, stackTrace) {
                            if (_selectedImage != null) {
                              return Image.file(
                                _selectedImage!,
                                width: double.infinity,
                                height: double.infinity,
                                fit: BoxFit.contain,
                              );
                            }
                            return const Center(
                                child: Icon(Icons.broken_image,
                                    size: 64, color: Colors.grey));
                          },
                        )
                      : Image.file(
                          _selectedImage!,
                          width: double.infinity,
                          height: double.infinity,
                          fit: BoxFit.contain,
                        ),
                ),
                Positioned(
                  top: 8,
                  right: 8,
                  child: IconButton(
                    onPressed: _removeImage,
                    icon: const Icon(Icons.close),
                    style: IconButton.styleFrom(
                      backgroundColor: AppTheme.danger,
                      foregroundColor: Colors.white,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildResults() {
    return GlassCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Center(
            child: Text(
              AppStrings.analysisResult,
              style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                    fontWeight: FontWeight.w700,
                  ),
            ),
          ),
          const SizedBox(height: 24),
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: 0.03),
              borderRadius: BorderRadius.circular(12),
              border: const Border(
                left: BorderSide(color: AppTheme.primary, width: 4),
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  AppStrings.diseaseDetected.toUpperCase(),
                  style: Theme.of(context).textTheme.titleSmall?.copyWith(
                        letterSpacing: 1,
                      ),
                ),
                const SizedBox(height: 8),
                ShaderMask(
                  shaderCallback: (bounds) => const LinearGradient(
                    colors: [AppTheme.warning, Colors.orange],
                  ).createShader(bounds),
                  child: Text(
                    _result!.name,
                    style: const TextStyle(
                      fontSize: 24,
                      fontWeight: FontWeight.w700,
                      color: Colors.white,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: 0.03),
              borderRadius: BorderRadius.circular(12),
              border: const Border(
                left: BorderSide(color: AppTheme.secondary, width: 4),
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  AppStrings.confidence.toUpperCase(),
                  style: Theme.of(context).textTheme.titleSmall?.copyWith(
                        letterSpacing: 1,
                      ),
                ),
                const SizedBox(height: 16),
                ConfidenceMeter(confidence: _result!.confidence),
              ],
            ),
          ),
          const SizedBox(height: 16),
          if (_result!.yoloTime != null)
            Padding(
              padding: const EdgeInsets.only(bottom: 16),
              child: Row(
                children: [
                  Expanded(
                    child: Container(
                      padding: const EdgeInsets.symmetric(vertical: 12),
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.03),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: Colors.white10),
                      ),
                      child: Column(
                        children: [
                          const Text("AI (YOLO)",
                              style: TextStyle(
                                  color: Colors.white54, fontSize: 11)),
                          const SizedBox(height: 4),
                          Text("${_result!.yoloTime!.toStringAsFixed(3)}s",
                              style: const TextStyle(
                                  color: AppTheme.secondary,
                                  fontWeight: FontWeight.bold)),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Container(
                      padding: const EdgeInsets.symmetric(vertical: 12),
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.03),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: Colors.white10),
                      ),
                      child: Column(
                        children: [
                          const Text("TỔNG CỘNG",
                              style: TextStyle(
                                  color: Colors.white54, fontSize: 11)),
                          const SizedBox(height: 4),
                          Text("${_result!.totalTime!.toStringAsFixed(3)}s",
                              style: const TextStyle(
                                  color: AppTheme.success,
                                  fontWeight: FontWeight.bold)),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            ),
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: 0.03),
              borderRadius: BorderRadius.circular(12),
              border: const Border(
                left: BorderSide(color: AppTheme.accent, width: 4),
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  AppStrings.treatment.toUpperCase(),
                  style: Theme.of(context).textTheme.titleSmall?.copyWith(
                        letterSpacing: 1,
                      ),
                ),
                const SizedBox(height: 8),
                MarkdownBody(
                  data: _result!.treatment,
                  styleSheet: MarkdownStyleSheet(
                    p: Theme.of(context).textTheme.bodyMedium?.copyWith(
                          height: 1.5,
                        ),
                    strong: const TextStyle(fontWeight: FontWeight.bold),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  void _showImageSourceDialog() {
    showModalBottomSheet(
      context: context,
      backgroundColor: AppTheme.bgGradientMid,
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
                leading: const Icon(Icons.camera, color: AppTheme.primary),
                title: const Text(AppStrings.takePhoto),
                onTap: () {
                  Navigator.pop(context);
                  _pickImage(ImageSource.camera);
                },
              ),
              ListTile(
                leading:
                    const Icon(Icons.photo_library, color: AppTheme.secondary),
                title: const Text(AppStrings.selectImage),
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
}

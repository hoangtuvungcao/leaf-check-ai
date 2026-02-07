import 'package:flutter/material.dart';
import '../../core/app_theme.dart';
import '../glass_card.dart';

class AboutSection extends StatelessWidget {
  const AboutSection({super.key});

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        const SizedBox(height: 48),
        Text(
          'Giới Thiệu Dự Án',
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                fontWeight: FontWeight.bold,
                color: Colors.white,
              ),
        ),
        const SizedBox(height: 8),
        const Text(
          'Ứng dụng AI hỗ trợ nông nghiệp thông minh',
          style: TextStyle(color: Colors.white70),
        ),
        const SizedBox(height: 24),
        GridView.count(
          crossAxisCount: MediaQuery.of(context).size.width > 600 ? 4 : 2,
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          mainAxisSpacing: 16,
          crossAxisSpacing: 16,
          childAspectRatio: 0.75, // Tăng chiều cao thẻ để tránh tràn văn bản
          children: [
            _buildFeatureCard(
              context,
              '🧠',
              'Trí tuệ nhân tạo',
              'Sử dụng mô hình Deep Learning YOLOv8, được huấn luyện trên hàng chục nghìn hình ảnh.',
            ),
            _buildFeatureCard(
              context,
              '🌱',
              'Đa dạng cây trồng',
              'Hỗ trợ nhận diện 19+ loại bệnh trên các cây như: Cà chua, Khoai tây, Cà phê...',
            ),
            _buildFeatureCard(
              context,
              '⚡',
              'Nhanh chóng',
              'Kết quả phân tích được trả về trong vài giây, giúp phát hiện sớm và xử lý kịp thời.',
            ),
            _buildFeatureCard(
              context,
              '📱',
              'Dễ sử dụng',
              'Giao diện thân thiện, chỉ cần chụp ảnh lá cây và tải lên để nhận kết quả.',
            ),
          ],
        ),
      ],
    );
  }

  Widget _buildFeatureCard(
      BuildContext context, String icon, String title, String description) {
    return GlassCard(
      child: Padding(
        padding: const EdgeInsets.all(12.0),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          mainAxisAlignment: MainAxisAlignment.start,
          children: [
            Text(icon, style: const TextStyle(fontSize: 32)),
            const SizedBox(height: 12),
            Text(
              title,
              style: const TextStyle(
                fontWeight: FontWeight.bold,
                fontSize: 14,
                color: AppTheme.secondary,
              ),
              textAlign: TextAlign.center,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: 8),
            Flexible(
              child: Text(
                description,
                style: const TextStyle(
                    fontSize: 11,
                    color: Colors.white70), // Giảm size chữ một chút
                textAlign: TextAlign.center,
                maxLines: 4, // Cho phép thêm dòng
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

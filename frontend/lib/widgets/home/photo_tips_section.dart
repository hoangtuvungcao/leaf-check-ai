import 'package:flutter/material.dart';
import '../../core/app_theme.dart';
import '../glass_card.dart';

class PhotoTipsSection extends StatelessWidget {
  const PhotoTipsSection({super.key});

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        const SizedBox(height: 48),
        Text(
          'Mẹo Chụp Ảnh',
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                fontWeight: FontWeight.bold,
                color: Colors.white,
              ),
        ),
        const SizedBox(height: 8),
        const Text(
          'Để AI nhận diện chính xác nhất',
          style: TextStyle(color: Colors.white70),
        ),
        const SizedBox(height: 24),
        Row(
          children: [
            Expanded(
              child: _buildTipCard(
                context,
                'Nên làm ✅',
                [
                  'Chụp 1 lá riêng lẻ',
                  'Nền trơn (giấy trắng/đen)',
                  'Ánh sáng đều',
                  'Ảnh rõ nét',
                ],
                AppTheme.success,
              ),
            ),
            const SizedBox(width: 16),
            Expanded(
              child: _buildTipCard(
                context,
                'Không nên ❌',
                [
                  'Ghép nhiều ảnh',
                  'Nền lộn xộn',
                  'Bóng mờ che khuất',
                  'Ảnh quá tối/sáng',
                ],
                AppTheme.danger,
              ),
            ),
          ],
        ),
        const SizedBox(height: 48),
      ],
    );
  }

  Widget _buildTipCard(
      BuildContext context, String title, List<String> tips, Color color) {
    return GlassCard(
      child: Padding(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          children: [
            Text(
              title,
              style: TextStyle(
                fontWeight: FontWeight.bold,
                fontSize: 18,
                color: color,
              ),
            ),
            const Divider(color: Colors.white10),
            ...tips
                .map((tip) => Padding(
                      padding: const EdgeInsets.symmetric(vertical: 4),
                      child: Row(
                        children: [
                          Icon(Icons.circle,
                              size: 6, color: color.withValues(alpha: 0.7)),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              tip,
                              style: const TextStyle(
                                  color: Colors.white70, fontSize: 13),
                            ),
                          ),
                        ],
                      ),
                    )),
          ],
        ),
      ),
    );
  }
}

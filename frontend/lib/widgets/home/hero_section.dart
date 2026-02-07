import 'package:flutter/material.dart';
import '../../core/app_theme.dart';

class HeroSection extends StatelessWidget {
  const HeroSection({super.key});

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        ShaderMask(
          shaderCallback: (bounds) =>
              AppTheme.accentGradient.createShader(bounds),
          child: Text(
            'Chẩn Đoán Bệnh Cây Trồng bằng AI',
            style: Theme.of(context).textTheme.headlineMedium?.copyWith(
                  fontWeight: FontWeight.w800,
                  fontSize: 32,
                  color: Colors.white,
                ),
            textAlign: TextAlign.center,
          ),
        ),
        const SizedBox(height: 16),
        Text(
          'Công nghệ trí tuệ nhân tạo tiên tiến giúp phát hiện sớm và chính xác bệnh hại trên lá cây. Chỉ cần tải ảnh lên và nhận kết quả trong vài giây.',
          style: Theme.of(context).textTheme.bodyLarge?.copyWith(
                color: Colors.white.withValues(alpha: 0.9),
                height: 1.5,
              ),
          textAlign: TextAlign.center,
        ),
      ],
    );
  }
}

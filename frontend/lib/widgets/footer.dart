import 'package:flutter/material.dart';
import '../core/app_theme.dart';

class Footer extends StatelessWidget {
  const Footer({super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 32, horizontal: 16),
      width: double.infinity,
      decoration: const BoxDecoration(
        color: Colors.transparent,
        border: Border(top: BorderSide(color: AppTheme.glassBorder)),
      ),
      child: Column(
        children: [
          const Text(
            "© 2026 CLB Tin học TNU - Đại học Tây Nguyên.",
            style: TextStyle(
              color: AppTheme.textMuted,
              fontSize: 14,
            ),
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 8),
          Text(
            "Powered by Gemini & YOLOv8",
            style: TextStyle(
              color: AppTheme.textMuted.withValues(alpha: 0.5),
              fontSize: 12,
            ),
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }
}

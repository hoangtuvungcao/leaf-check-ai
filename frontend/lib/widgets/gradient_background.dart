import 'package:flutter/material.dart';
import '../core/app_theme.dart';

class GradientBackground extends StatefulWidget {
  final Widget child;

  const GradientBackground({super.key, required this.child});

  @override
  State<GradientBackground> createState() => _GradientBackgroundState();
}

class _GradientBackgroundState extends State<GradientBackground>
    with SingleTickerProviderStateMixin {
  late AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      duration: const Duration(seconds: 10),
      vsync: this,
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, child) {
        return Container(
          decoration: const BoxDecoration(
            gradient: AppTheme.backgroundGradient,
          ),
          child: CustomPaint(
            painter: _GradientCirclesPainter(_controller.value),
            child: widget.child,
          ),
        );
      },
    );
  }
}

class _GradientCirclesPainter extends CustomPainter {
  final double animationValue;

  _GradientCirclesPainter(this.animationValue);

  @override
  void paint(Canvas canvas, Size size) {
    final paint1 = Paint()
      ..shader = RadialGradient(
        colors: [
          AppTheme.primary.withValues(alpha: 0.15),
          Colors.transparent,
        ],
        stops: const [0.0, 0.5],
      ).createShader(Rect.fromCircle(
        center: Offset(size.width * 0.2, size.height * 0.8),
        radius: size.width * 0.5,
      ));

    canvas.drawCircle(
      Offset(size.width * 0.2, size.height * 0.8),
      size.width * 0.5,
      paint1,
    );

    final paint2 = Paint()
      ..shader = RadialGradient(
        colors: [
          AppTheme.secondary.withValues(alpha: 0.15),
          Colors.transparent,
        ],
        stops: const [0.0, 0.5],
      ).createShader(Rect.fromCircle(
        center: Offset(size.width * 0.8, size.height * 0.2),
        radius: size.width * 0.5,
      ));

    canvas.drawCircle(
      Offset(size.width * 0.8, size.height * 0.2),
      size.width * 0.5,
      paint2,
    );

    final paint3 = Paint()
      ..shader = RadialGradient(
        colors: [
          AppTheme.accent.withValues(alpha: 0.1),
          Colors.transparent,
        ],
        stops: const [0.0, 0.4],
      ).createShader(Rect.fromCircle(
        center: Offset(size.width * 0.4 + (animationValue * 0.2 * size.width),
            size.height * 0.4),
        radius: size.width * 0.4,
      ));

    canvas.drawCircle(
      Offset(size.width * 0.4 + (animationValue * 0.2 * size.width),
          size.height * 0.4),
      size.width * 0.4,
      paint3,
    );
  }

  @override
  bool shouldRepaint(_GradientCirclesPainter oldDelegate) {
    return oldDelegate.animationValue != animationValue;
  }
}

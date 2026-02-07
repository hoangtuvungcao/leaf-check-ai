import 'package:flutter/material.dart';
import '../../core/app_theme.dart';
import '../glass_card.dart';

class TeamSection extends StatelessWidget {
  const TeamSection({super.key});

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        const SizedBox(height: 48),
        Text(
          'Đội Ngũ Phát Triển',
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                fontWeight: FontWeight.bold,
                color: Colors.white,
              ),
        ),
        const SizedBox(height: 8),
        const Text(
          'CLB Tin học TNU - Đại học Tây Nguyên',
          style: TextStyle(color: Colors.white70),
        ),
        const SizedBox(height: 24),
        GridView.count(
          crossAxisCount: MediaQuery.of(context).size.width > 600 ? 4 : 2,
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          mainAxisSpacing: 16,
          crossAxisSpacing: 16,
          childAspectRatio: 0.65,
          children: [
            _buildTeamCard(
              context,
              '👨‍🎓',
              'Nguyễn Văn Trọng',
              'Trưởng nhóm',
              'Phụ trách thiết kế kiến trúc hệ thống và AI.',
            ),
            _buildTeamCard(
              context,
              '👨',
              'Nguyễn Văn Trọng',
              'Lập trình viên AI',
              'Thu thập, xử lý dữ liệu và tối ưu hóa.',
            ),
            _buildTeamCard(
              context,
              '👨',
              'Nguyễn Văn Trọng',
              'Lập trình viên',
              'Phát triển giao diện và tích hợp API.',
            ),
          ],
        ),
      ],
    );
  }

  Widget _buildTeamCard(BuildContext context, String avatar, String name,
      String role, String desc,
      {bool isMentor = false}) {
    return GlassCard(
      child: Padding(
        padding: const EdgeInsets.all(10.0),
        child: Column(
          children: [
            Text(avatar,
                style: const TextStyle(fontSize: 40)),
            const SizedBox(height: 8),
            Text(
              name,
              style: TextStyle(
                fontWeight: FontWeight.bold,
                fontSize: 13, 
                color: isMentor ? AppTheme.warning : Colors.white,
              ),
              textAlign: TextAlign.center,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: 2),
            Text(
              role,
              style: const TextStyle(
                fontSize: 11,
                color: AppTheme.primary,
                fontWeight: FontWeight.w500,
              ),
              textAlign: TextAlign.center,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: 8),
            Expanded(
              child: Text(
                desc,
                style: const TextStyle(
                    fontSize: 10, color: Colors.white60),
                textAlign: TextAlign.center,
                maxLines: 4,
                overflow: TextOverflow.fade,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

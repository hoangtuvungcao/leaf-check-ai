import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/auth_provider.dart';
import '../../core/app_theme.dart';

import '../../widgets/gradient_background.dart';
import '../../widgets/glass_card.dart';
import 'overview_tab.dart';
import 'training_tab.dart';
import 'settings_tab.dart';
import 'data_tab.dart';

class AdminDashboard extends StatefulWidget {
  const AdminDashboard({super.key});

  @override
  State<AdminDashboard> createState() => _AdminDashboardState();
}

class _AdminDashboardState extends State<AdminDashboard> {
  int _selectedIndex = 0;
  bool _isSidebarCollapsed = false;

  final List<Widget> _tabs = [
    const OverviewTab(),
    const TrainingTab(),
    const SettingsTab(),
    const DataTab(),
  ];

  @override
  Widget build(BuildContext context) {
    final user = Provider.of<AuthProvider>(context).user;
    final isMobile = MediaQuery.of(context).size.width < 800;

    Widget sidebarContent([bool isDrawer = false]) => GlassCard(
          borderRadius: isDrawer ? 0 : 0,
          child: Column(
            children: [
              Padding(
                padding: const EdgeInsets.all(24.0),
                child: Row(
                  children: [
                    Image.asset(
                      'logo.png',
                      height: 32,
                      errorBuilder: (context, error, stackTrace) => const Icon(
                          Icons.admin_panel_settings,
                          color: AppTheme.primary,
                          size: 32),
                    ),
                    if (!isDrawer && !_isSidebarCollapsed || isDrawer) ...[
                      const SizedBox(width: 12),
                      const Expanded(
                        child: Text(
                          'Admin Portal',
                          style: TextStyle(
                            color: AppTheme.primary,
                            fontSize: 18,
                            fontWeight: FontWeight.bold,
                          ),
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              const Divider(color: Colors.white24),

              Expanded(
                child: ListView(
                  padding: const EdgeInsets.symmetric(vertical: 16),
                  children: [
                    InkWell(
                      onTap: () {
                        Navigator.pushReplacementNamed(context, '/home');
                      },
                      child: Container(
                        margin: const EdgeInsets.symmetric(
                            horizontal: 16, vertical: 4),
                        padding: const EdgeInsets.symmetric(
                            vertical: 12, horizontal: 16),
                        child: Row(
                          mainAxisAlignment: (!isDrawer && _isSidebarCollapsed)
                              ? MainAxisAlignment.center
                              : MainAxisAlignment.start,
                          children: [
                            const Icon(Icons.home_rounded,
                                color: Colors.white70, size: 24),
                            if (isDrawer || !_isSidebarCollapsed) ...[
                              const SizedBox(width: 16),
                              const Text('Về Trang Chủ',
                                  style: TextStyle(color: Colors.white70)),
                            ]
                          ],
                        ),
                      ),
                    ),
                    const Divider(color: Colors.white24, height: 16),
                    _buildNavItem(0, Icons.dashboard_rounded, 'Tổng Quan',
                        isDrawer: isDrawer),
                    _buildNavItem(
                        1, Icons.model_training_rounded, 'Huấn Luyện AI',
                        isDrawer: isDrawer),
                    _buildNavItem(2, Icons.settings_rounded, 'Cài Đặt Hệ Thống',
                        isDrawer: isDrawer),
                    _buildNavItem(3, Icons.dataset_rounded, 'Quản Lý Dữ Liệu',
                        isDrawer: isDrawer),
                  ],
                ),
              ),

              const Divider(color: Colors.white24),
              Padding(
                padding: const EdgeInsets.all(16.0),
                child: (!isDrawer && _isSidebarCollapsed)
                    ? IconButton(
                        icon: const Icon(Icons.logout, color: Colors.white70),
                        onPressed: () {
                          Provider.of<AuthProvider>(context, listen: false)
                              .logout();
                          Navigator.pushReplacementNamed(context, '/login');
                        })
                    : Row(
                        children: [
                          CircleAvatar(
                            backgroundColor: AppTheme.secondary,
                            child: Text(user?.fullName[0].toUpperCase() ?? 'A'),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  user?.fullName ?? 'Admin',
                                  style: const TextStyle(
                                      color: Colors.white,
                                      fontWeight: FontWeight.bold),
                                  overflow: TextOverflow.ellipsis,
                                ),
                                InkWell(
                                  onTap: () {
                                    Provider.of<AuthProvider>(context,
                                            listen: false)
                                        .logout();
                                    Navigator.pushReplacementNamed(
                                        context, '/login');
                                  },
                                  child: const Text(
                                    'Đăng xuất',
                                    style: TextStyle(
                                        color: Colors.white54, fontSize: 12),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
              ),

              if (!isDrawer) ...[
                IconButton(
                  icon: Icon(
                    _isSidebarCollapsed
                        ? Icons.arrow_forward_ios
                        : Icons.arrow_back_ios,
                    color: Colors.white54,
                    size: 16,
                  ),
                  onPressed: () {
                    setState(() {
                      _isSidebarCollapsed = !_isSidebarCollapsed;
                    });
                  },
                ),
                const SizedBox(height: 16),
              ],
            ],
          ),
        );

    return Scaffold(
      extendBodyBehindAppBar: true,
      appBar: isMobile
          ? AppBar(
              title: const Text("Admin"),
              backgroundColor: Colors.transparent,
              elevation: 0,
              flexibleSpace: Container(
                decoration: const BoxDecoration(
                  gradient: AppTheme.primaryGradient,
                ),
              ),
            )
          : null,
      drawer: isMobile
          ? Drawer(
              child: Container(
                color: AppTheme.bgGradientStart,
                child: sidebarContent(true),
              ),
            )
          : null,
      body: GradientBackground(
        child: isMobile
            ? _tabs[_selectedIndex]
            : Row(
                children: [
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 300),
                    width: _isSidebarCollapsed ? 80 : 280,
                    child: sidebarContent(false),
                  ),
                  Expanded(
                    child: paddingWrapper(_tabs[_selectedIndex]),
                  ),
                ],
              ),
      ),
    );
  }

  Widget paddingWrapper(Widget child) {
    return Padding(padding: const EdgeInsets.all(24.0), child: child);
  }

  Widget _buildNavItem(int index, IconData icon, String label,
      {bool isDrawer = false}) {
    final isSelected = _selectedIndex == index;
    final isCollapsed = !isDrawer && _isSidebarCollapsed;

    return InkWell(
      onTap: () {
        setState(() => _selectedIndex = index);
        if (isDrawer) {
          Navigator.pop(context);
        }
      },
      child: Container(
        margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 16),
        decoration: BoxDecoration(
          color: isSelected
              ? AppTheme.primary.withValues(alpha: 0.2)
              : Colors.transparent,
          borderRadius: BorderRadius.circular(10),
          border: isSelected
              ? Border.all(color: AppTheme.primary.withValues(alpha: 0.5))
              : null,
        ),
        child: Row(
          mainAxisAlignment:
              isCollapsed ? MainAxisAlignment.center : MainAxisAlignment.start,
          children: [
            Icon(
              icon,
              color: isSelected ? AppTheme.primary : Colors.white70,
              size: 24,
            ),
            if (!isCollapsed) ...[
              const SizedBox(width: 16),
              Expanded(
                child: Text(
                  label,
                  style: TextStyle(
                    color: isSelected ? Colors.white : Colors.white70,
                    fontWeight:
                        isSelected ? FontWeight.bold : FontWeight.normal,
                  ),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

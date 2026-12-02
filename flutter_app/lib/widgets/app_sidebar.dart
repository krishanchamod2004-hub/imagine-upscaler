import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../theme/colors.dart';
import '../theme/spacing.dart';
import '../providers/app_state.dart';

class AppSidebar extends StatefulWidget {
  const AppSidebar({super.key});

  @override
  State<AppSidebar> createState() => _AppSidebarState();
}

class _AppSidebarState extends State<AppSidebar> {
  bool _collapsed = false;

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final screenW = MediaQuery.of(context).size.width;
    final bool isCollapsed = _collapsed || screenW < 1180;
    final double width = isCollapsed ? AppSpacing.sidebarCollapsed : AppSpacing.sidebarExpanded;
    final bool reduceMotion = MediaQuery.of(context).disableAnimations;

    final navItems = [
      {'icon': Icons.image_outlined, 'activeIcon': Icons.image, 'label': 'Image Upscaler'},
      {'icon': Icons.movie_creation_outlined, 'activeIcon': Icons.movie_creation, 'label': 'Video Upscaler'},
      {'icon': Icons.folder_copy_outlined, 'activeIcon': Icons.folder_copy, 'label': 'Batch Processing'},
      {'icon': Icons.history_outlined, 'activeIcon': Icons.history, 'label': 'Processing History'},
      {'icon': Icons.psychology_outlined, 'activeIcon': Icons.psychology, 'label': 'AI Models'},
      {'icon': Icons.settings_outlined, 'activeIcon': Icons.settings, 'label': 'Settings'},
      {'icon': Icons.info_outline, 'activeIcon': Icons.info, 'label': 'About'},
    ];

    return AnimatedContainer(
      duration: reduceMotion ? Duration.zero : const Duration(milliseconds: 180),
      curve: Curves.easeOut,
      width: width,
      decoration: const BoxDecoration(
        color: AppColors.sidebarBackground,
        border: Border(
          right: BorderSide(color: AppColors.border, width: 1),
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Brand Header + Collapse Toggle
          Container(
            height: AppSpacing.headerHeight,
            padding: EdgeInsets.symmetric(horizontal: isCollapsed ? 14 : 16),
            decoration: const BoxDecoration(
              border: Border(bottom: BorderSide(color: AppColors.border)),
            ),
            child: Row(
              mainAxisAlignment: isCollapsed ? MainAxisAlignment.center : MainAxisAlignment.spaceBetween,
              children: [
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 34,
                      height: 34,
                      decoration: BoxDecoration(
                        color: AppColors.white,
                        borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
                        border: Border.all(color: AppColors.border),
                      ),
                      child: ClipRRect(
                        borderRadius: BorderRadius.circular(6),
                        child: Image.asset('assets/logo.png', width: 32, height: 32, fit: BoxFit.contain),
                      ),
                    ),
                    if (!isCollapsed) ...[
                      const SizedBox(width: 10),
                      Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'IMAGINE',
                            style: TextStyle(
                              fontSize: 15,
                              fontWeight: FontWeight.w800,
                              color: AppColors.primaryNavy,
                              letterSpacing: 0.6,
                            ),
                          ),
                          Row(
                            children: [
                              const Text(
                                'AI Studio',
                                style: TextStyle(
                                  fontSize: 11,
                                  fontWeight: FontWeight.w600,
                                  color: AppColors.primaryBlue,
                                ),
                              ),
                              const SizedBox(width: 4),
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 1),
                                decoration: BoxDecoration(
                                  color: AppColors.primaryNavy,
                                  borderRadius: BorderRadius.circular(3),
                                ),
                                child: const Text(
                                  'PRO',
                                  style: TextStyle(fontSize: 8.5, fontWeight: FontWeight.w800, color: Colors.white),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ],
                  ],
                ),
                if (!isCollapsed && screenW >= 1180)
                  IconButton(
                    tooltip: 'Collapse Sidebar',
                    icon: const Icon(Icons.menu_open, size: 18, color: AppColors.secondaryText),
                    onPressed: () => setState(() => _collapsed = true),
                    padding: EdgeInsets.zero,
                    constraints: const BoxConstraints(minWidth: 28, minHeight: 28),
                  ),
              ],
            ),
          ),

          if (isCollapsed && screenW >= 1180)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Center(
                child: IconButton(
                  tooltip: 'Expand Sidebar',
                  icon: const Icon(Icons.chevron_right, size: 18, color: AppColors.secondaryText),
                  onPressed: () => setState(() => _collapsed = false),
                ),
              ),
            ),

          const SizedBox(height: 10),

          // Navigation List
          Expanded(
            child: ListView.builder(
              padding: EdgeInsets.symmetric(horizontal: isCollapsed ? 10 : 12),
              itemCount: navItems.length,
              itemBuilder: (context, index) {
                final item = navItems[index];
                final bool isSelected = state.currentIndex == index;
                final label = item['label'] as String;

                Widget tile = InkWell(
                  borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
                  onTap: () => state.setPage(index),
                  hoverColor: AppColors.hoverBlue.withOpacity(0.6),
                  child: Container(
                    height: 42,
                    padding: EdgeInsets.symmetric(horizontal: isCollapsed ? 0 : 12),
                    decoration: BoxDecoration(
                      color: isSelected ? AppColors.hoverBlue : Colors.transparent,
                      borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
                      border: isSelected
                          ? Border.all(color: AppColors.primaryBlue.withOpacity(0.22))
                          : null,
                    ),
                    child: Row(
                      mainAxisAlignment: isCollapsed ? MainAxisAlignment.center : MainAxisAlignment.start,
                      children: [
                        if (isSelected && !isCollapsed)
                          Container(
                            width: 3,
                            height: 18,
                            margin: const EdgeInsets.only(right: 9),
                            decoration: BoxDecoration(
                              color: AppColors.primaryBlue,
                              borderRadius: BorderRadius.circular(2),
                            ),
                          ),
                        Icon(
                          isSelected ? item['activeIcon'] as IconData : item['icon'] as IconData,
                          size: 19,
                          color: isSelected ? AppColors.primaryBlue : AppColors.secondaryText,
                        ),
                        if (!isCollapsed) ...[
                          const SizedBox(width: 11),
                          Expanded(
                            child: Text(
                              label,
                              overflow: TextOverflow.ellipsis,
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                                color: isSelected ? AppColors.primaryBlue : AppColors.primaryNavy,
                              ),
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                );

                if (isCollapsed) {
                  tile = Tooltip(message: label, child: tile);
                }

                return Padding(
                  padding: const EdgeInsets.only(bottom: 4),
                  child: tile,
                );
              },
            ),
          ),

          // Footer Hardware Pill
          if (!isCollapsed)
            Container(
              margin: const EdgeInsets.all(12),
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: AppColors.inputBackground,
                borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
                border: Border.all(color: AppColors.border),
              ),
              child: Row(
                children: [
                  Container(
                    width: 8,
                    height: 8,
                    decoration: BoxDecoration(
                      color: state.engineStatus.vulkanReady ? AppColors.successGreen : AppColors.warningOrange,
                      shape: BoxShape.circle,
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      state.engineStatus.vulkanReady ? 'Vulkan GPU Ready' : 'CPU Fallback Mode',
                      style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600, color: AppColors.primaryNavy),
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

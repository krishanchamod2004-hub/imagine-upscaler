import 'package:flutter/material.dart';
import '../theme/colors.dart';

class StatusBadge extends StatelessWidget {
  final String label;
  final bool isSuccess;
  final bool isWarning;
  final IconData? icon;

  const StatusBadge({
    super.key,
    required this.label,
    this.isSuccess = true,
    this.isWarning = false,
    this.icon,
  });

  @override
  Widget build(BuildContext context) {
    Color bg;
    Color fg;
    Color border;

    if (isWarning) {
      bg = const Color(0xFFFEF3C7);
      fg = const Color(0xFFB45309);
      border = const Color(0xFFFDE68A);
    } else if (isSuccess) {
      bg = const Color(0xFFECFDF5);
      fg = AppColors.successGreen;
      border = const Color(0xFFA7F3D0);
    } else {
      bg = const Color(0xFFFEF2F2);
      fg = AppColors.errorRed;
      border = const Color(0xFFFECACA);
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: border),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 13, color: fg),
            const SizedBox(width: 5),
          ] else ...[
            Container(
              width: 7,
              height: 7,
              decoration: BoxDecoration(
                color: fg,
                shape: BoxShape.circle,
              ),
            ),
            const SizedBox(width: 6),
          ],
          Text(
            label,
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: fg,
            ),
          ),
        ],
      ),
    );
  }
}

import 'package:flutter/material.dart';
import '../theme/colors.dart';
import '../theme/spacing.dart';

class StudioPanel extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry? padding;
  final String? title;
  final IconData? icon;
  final Widget? trailing;

  const StudioPanel({
    super.key,
    required this.child,
    this.padding,
    this.title,
    this.icon,
    this.trailing,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: padding ?? const EdgeInsets.all(AppSpacing.lg),
      decoration: BoxDecoration(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(AppSpacing.radiusMd),
        border: Border.all(color: AppColors.border),
        boxShadow: const [
          BoxShadow(
            color: AppColors.cardShadow,
            blurRadius: 10,
            offset: Offset(0, 2),
          ),
        ],
      ),
      child: title == null
          ? child
          : Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Row(
                  children: [
                    if (icon != null) ...[
                      Icon(icon, size: 17, color: AppColors.primaryBlue),
                      const SizedBox(width: 8),
                    ],
                    Expanded(
                      child: Text(
                        title!,
                        style: const TextStyle(
                          fontSize: 13.5,
                          fontWeight: FontWeight.w700,
                          color: AppColors.primaryNavy,
                        ),
                      ),
                    ),
                    if (trailing != null) trailing!,
                  ],
                ),
                const SizedBox(height: 12),
                const Divider(),
                const SizedBox(height: 12),
                child,
              ],
            ),
    );
  }
}

class StudioSectionLabel extends StatelessWidget {
  final String text;
  const StudioSectionLabel(this.text, {super.key});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Text(
        text.toUpperCase(),
        style: const TextStyle(
          fontSize: 10.5,
          fontWeight: FontWeight.w700,
          letterSpacing: 0.7,
          color: AppColors.secondaryText,
        ),
      ),
    );
  }
}

class StudioDropdown<T> extends StatelessWidget {
  final String label;
  final T value;
  final List<DropdownMenuItem<T>> items;
  final ValueChanged<T?>? onChanged;

  const StudioDropdown({
    super.key,
    required this.label,
    required this.value,
    required this.items,
    this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: const TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w600,
            color: AppColors.primaryNavy,
          ),
        ),
        const SizedBox(height: 5),
        DropdownButtonFormField<T>(
          value: value,
          items: items,
          onChanged: onChanged,
          isExpanded: true,
          style: const TextStyle(fontSize: 12.5, color: AppColors.primaryNavy, fontWeight: FontWeight.w500),
          decoration: const InputDecoration(
            isDense: true,
            contentPadding: EdgeInsets.symmetric(horizontal: 11, vertical: 9),
          ),
        ),
      ],
    );
  }
}

class StudioSegmentedControl<T> extends StatelessWidget {
  final T value;
  final Map<T, String> segments;
  final ValueChanged<T> onChanged;

  const StudioSegmentedControl({
    super.key,
    required this.value,
    required this.segments,
    required this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(3),
      decoration: BoxDecoration(
        color: AppColors.inputBackground,
        borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
        border: Border.all(color: AppColors.border),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: segments.entries.map((e) {
          final selected = e.key == value;
          return GestureDetector(
            onTap: () => onChanged(e.key),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 140),
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
              decoration: BoxDecoration(
                color: selected ? AppColors.white : Colors.transparent,
                borderRadius: BorderRadius.circular(6),
                boxShadow: selected
                    ? const [BoxShadow(color: AppColors.cardShadow, blurRadius: 4, offset: Offset(0, 1))]
                    : null,
              ),
              child: Text(
                e.value,
                style: TextStyle(
                  fontSize: 12.5,
                  fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
                  color: selected ? AppColors.primaryBlue : AppColors.secondaryText,
                ),
              ),
            ),
          );
        }).toList(),
      ),
    );
  }
}

class StudioMetaChip extends StatelessWidget {
  final String label;
  final String value;

  const StudioMetaChip({super.key, required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(label, style: const TextStyle(fontSize: 10.5, color: AppColors.secondaryText)),
        const SizedBox(height: 2),
        Text(
          value,
          style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, color: AppColors.primaryNavy),
        ),
      ],
    );
  }
}

class CheckerboardBackground extends StatelessWidget {
  final Widget child;
  const CheckerboardBackground({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    return CustomPaint(
      painter: _CheckerPainter(),
      child: child,
    );
  }
}

class _CheckerPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    const double cell = 14.0;
    final pLight = Paint()..color = AppColors.checkerLight;
    final pDark = Paint()..color = AppColors.checkerDark;
    canvas.drawRect(Offset.zero & size, pLight);
    for (double y = 0; y < size.height; y += cell) {
      final int row = (y ~/ cell);
      for (double x = (row.isEven ? 0 : cell); x < size.width; x += cell * 2) {
        canvas.drawRect(Rect.fromLTWH(x, y, cell, cell), pDark);
      }
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

enum StudioButtonVariant { primary, secondary, subtle, ghost, danger }

class StudioButton extends StatelessWidget {
  final String label;
  final IconData? icon;
  final VoidCallback? onPressed;
  final StudioButtonVariant variant;
  final double height;

  const StudioButton({
    super.key,
    required this.label,
    this.icon,
    this.onPressed,
    this.variant = StudioButtonVariant.secondary,
    this.height = AppSpacing.controlHeight,
  });

  @override
  Widget build(BuildContext context) {
    final bool enabled = onPressed != null;
    Color bg;
    Color fg;
    BorderSide? border;

    switch (variant) {
      case StudioButtonVariant.primary:
        bg = enabled ? AppColors.primaryBlue : AppColors.border;
        fg = AppColors.white;
        break;
      case StudioButtonVariant.subtle:
        bg = AppColors.hoverBlue;
        fg = enabled ? AppColors.primaryBlue : AppColors.mutedText;
        break;
      case StudioButtonVariant.ghost:
        bg = Colors.transparent;
        fg = enabled ? AppColors.primaryNavy : AppColors.mutedText;
        break;
      case StudioButtonVariant.danger:
        bg = const Color(0xFFFEF2F2);
        fg = enabled ? AppColors.errorRed : AppColors.mutedText;
        border = const BorderSide(color: Color(0xFFFECACA));
        break;
      case StudioButtonVariant.secondary:
        bg = AppColors.white;
        fg = enabled ? AppColors.primaryNavy : AppColors.mutedText;
        border = const BorderSide(color: AppColors.border);
        break;
    }

    return SizedBox(
      height: height,
      child: Material(
        color: bg,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
          side: border ?? BorderSide.none,
        ),
        child: InkWell(
          borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
          onTap: onPressed,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                if (icon != null) ...[
                  Icon(icon, size: 16, color: fg),
                  const SizedBox(width: 7),
                ],
                Text(
                  label,
                  style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: fg),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class StudioCollapsibleSection extends StatefulWidget {
  final String title;
  final String? subtitle;
  final IconData icon;
  final Widget child;
  final bool initiallyExpanded;

  const StudioCollapsibleSection({
    super.key,
    required this.title,
    this.subtitle,
    required this.icon,
    required this.child,
    this.initiallyExpanded = false,
  });

  @override
  State<StudioCollapsibleSection> createState() => _StudioCollapsibleSectionState();
}

class _StudioCollapsibleSectionState extends State<StudioCollapsibleSection> {
  late bool _expanded;

  @override
  void initState() {
    super.initState();
    _expanded = widget.initiallyExpanded;
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(AppSpacing.radiusMd),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        children: [
          InkWell(
            borderRadius: BorderRadius.circular(AppSpacing.radiusMd),
            onTap: () => setState(() => _expanded = !_expanded),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
              child: Row(
                children: [
                  Icon(widget.icon, size: 18, color: AppColors.primaryBlue),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          widget.title,
                          style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700, color: AppColors.primaryNavy),
                        ),
                        if (widget.subtitle != null)
                          Text(widget.subtitle!, style: const TextStyle(fontSize: 11.5, color: AppColors.secondaryText)),
                      ],
                    ),
                  ),
                  Icon(
                    _expanded ? Icons.keyboard_arrow_up : Icons.keyboard_arrow_down,
                    color: AppColors.secondaryText,
                  ),
                ],
              ),
            ),
          ),
          if (_expanded) ...[
            const Divider(),
            Padding(
              padding: const EdgeInsets.all(16),
              child: widget.child,
            ),
          ],
        ],
      ),
    );
  }
}

class StudioToast {
  static void show(BuildContext context, String message, {bool isError = false}) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        backgroundColor: isError ? AppColors.errorRed : AppColors.primaryNavy,
        content: Text(message, style: const TextStyle(color: AppColors.white, fontSize: 13, fontWeight: FontWeight.w500)),
        duration: const Duration(seconds: 3),
      ),
    );
  }
}

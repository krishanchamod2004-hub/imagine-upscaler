import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../theme/colors.dart';
import '../theme/spacing.dart';
import 'studio_widgets.dart';

class ComparisonSlider extends StatefulWidget {
  final String beforeImageUrl;
  final String afterImageUrl;
  final double height;

  const ComparisonSlider({
    super.key,
    required this.beforeImageUrl,
    required this.afterImageUrl,
    this.height = 480,
  });

  @override
  State<ComparisonSlider> createState() => _ComparisonSliderState();
}

class _ComparisonSliderState extends State<ComparisonSlider> {
  double _position = 0.5; // 0.0 to 1.0
  final FocusNode _focusNode = FocusNode();

  @override
  void dispose() {
    _focusNode.dispose();
    super.dispose();
  }

  void _setPosition(double val) {
    setState(() {
      _position = val.clamp(0.0, 1.0);
    });
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final totalWidth = constraints.maxWidth.isFinite && constraints.maxWidth > 0
            ? constraints.maxWidth
            : 800.0;
        final splitX = totalWidth * _position;
        final dividerLeft = (splitX - 1.5).clamp(0.0, totalWidth - 3.0);

        return Focus(
          focusNode: _focusNode,
          onKeyEvent: (node, event) {
            if (event is KeyDownEvent || event is KeyRepeatEvent) {
              if (event.logicalKey == LogicalKeyboardKey.arrowLeft) {
                _setPosition(_position - 0.03);
                return KeyEventResult.handled;
              } else if (event.logicalKey == LogicalKeyboardKey.arrowRight) {
                _setPosition(_position + 0.03);
                return KeyEventResult.handled;
              }
            }
            return KeyEventResult.ignored;
          },
          child: ClipRRect(
            borderRadius: BorderRadius.circular(AppSpacing.radiusMd),
            child: Container(
              height: widget.height,
              width: totalWidth,
              decoration: BoxDecoration(
                color: AppColors.previewSurface,
                border: Border.all(color: AppColors.border),
                borderRadius: BorderRadius.circular(AppSpacing.radiusMd),
              ),
              child: CheckerboardBackground(
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    // 1. Bottom Layer: Original ("BEFORE") at exact full container size
                    Positioned.fill(
                      child: Image.network(
                        widget.beforeImageUrl,
                        fit: BoxFit.contain,
                        alignment: Alignment.center,
                        gaplessPlayback: true,
                        errorBuilder: (ctx, err, stack) => const Center(
                          child: Text(
                            'Failed to load original image',
                            style: TextStyle(color: AppColors.secondaryText),
                          ),
                        ),
                      ),
                    ),

                    // 2. Top Layer: Upscaled ("AFTER") at exact same full container size,
                    // clipped strictly on the right side [splitX .. width]
                    Positioned.fill(
                      child: ClipRect(
                        clipper: _AfterRightClipper(_position),
                        child: Image.network(
                          widget.afterImageUrl,
                          fit: BoxFit.contain,
                          alignment: Alignment.center,
                          gaplessPlayback: true,
                          errorBuilder: (ctx, err, stack) => const Center(
                            child: Text(
                              'Failed to load upscaled image',
                              style: TextStyle(color: AppColors.secondaryText),
                            ),
                          ),
                        ),
                      ),
                    ),

                  // 3. Labels: "BEFORE" on left, "AFTER" on right
                  Positioned(
                    left: 16,
                    top: 16,
                    child: _buildBadge("BEFORE (ORIGINAL)", Colors.black54),
                  ),
                  Positioned(
                    right: 16,
                    top: 16,
                    child: _buildBadge("AFTER (AI UPSCALED)", AppColors.primaryBlue.withOpacity(0.9)),
                  ),

                  // 4. Draggable vertical divider line & handle
                  Positioned(
                    left: dividerLeft,
                    top: 0,
                    bottom: 0,
                    child: Container(
                      width: 3,
                      color: Colors.white,
                      child: Stack(
                        clipBehavior: Clip.none,
                        alignment: Alignment.center,
                        children: [
                          Positioned(
                            child: Container(
                              width: 36,
                              height: 36,
                              decoration: BoxDecoration(
                                color: Colors.white,
                                shape: BoxShape.circle,
                                border: Border.all(color: AppColors.primaryBlue, width: 2),
                                boxShadow: [
                                  BoxShadow(
                                    color: Colors.black.withOpacity(0.3),
                                    blurRadius: 8,
                                    offset: const Offset(0, 2),
                                  )
                                ],
                              ),
                              child: const Center(
                                child: Icon(
                                  Icons.compare_arrows,
                                  size: 20,
                                  color: AppColors.primaryNavy,
                                ),
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),

                  // 5. Mouse & Touch Drag / Tap Gesture Layer
                  Positioned.fill(
                    child: MouseRegion(
                      cursor: SystemMouseCursors.resizeLeftRight,
                      child: GestureDetector(
                        behavior: HitTestBehavior.translucent,
                        onHorizontalDragStart: (_) => _focusNode.requestFocus(),
                        onHorizontalDragUpdate: (details) {
                          _setPosition(_position + details.delta.dx / totalWidth);
                        },
                        onTapDown: (details) {
                          _focusNode.requestFocus();
                          _setPosition(details.localPosition.dx / totalWidth);
                        },
                      ),
                    ),
                  ),
                  ],
                ),
              ),
            ),
          ),
        );
      },
    );
  }

  Widget _buildBadge(String text, Color bg) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(6),
        border: Border.all(color: Colors.white24),
      ),
      child: Text(
        text,
        style: const TextStyle(
          color: Colors.white,
          fontSize: 11,
          fontWeight: FontWeight.w700,
          letterSpacing: 0.5,
        ),
      ),
    );
  }
}

class _AfterRightClipper extends CustomClipper<Rect> {
  final double position;
  _AfterRightClipper(this.position);

  @override
  Rect getClip(Size size) {
    final left = (size.width * position).clamp(0.0, size.width);
    return Rect.fromLTRB(left, 0, size.width, size.height);
  }

  @override
  bool shouldReclip(covariant _AfterRightClipper oldClipper) {
    return oldClipper.position != position;
  }
}

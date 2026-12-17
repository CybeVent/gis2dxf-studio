import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/main.dart';

void main() {
  testWidgets('GIS2DXF Studio smoke test', (WidgetTester tester) async {
    await tester.pumpWidget(const Gis2DxfApp());
    expect(find.text('GIS2DXF Studio'), findsOneWidget);
  });
}

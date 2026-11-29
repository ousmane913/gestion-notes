import 'dart:convert';

// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:gestion_notes_mobile/api_client.dart';
import 'package:gestion_notes_mobile/screens/admin_management_screen.dart';

void main() {
  testWidgets('keeps the section title readable beside the add button', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(540, 1020);
    tester.view.devicePixelRatio = 1.5;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(_app());
    await tester.pumpAndSettle();

    expect(tester.getSize(find.text('Étudiants · 1')).width, greaterThan(120));
    expect(
      tester.getSize(find.widgetWithText(FilledButton, 'Ajouter')).width,
      lessThan(200),
    );
    expect(tester.takeException(), isNull);
  });

  testWidgets('keeps program and class creation available', (tester) async {
    await tester.pumpWidget(_app());
    await tester.pumpAndSettle();

    await tester.tap(find.widgetWithText(ChoiceChip, 'Filières'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Ajouter'));
    await tester.pumpAndSettle();
    expect(find.text('Nom de la filière'), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(ChoiceChip, 'Classes'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Ajouter'));
    await tester.pumpAndSettle();
    expect(find.text('Nom de la classe'), findsOneWidget);
    expect(find.text('Filière'), findsOneWidget);
  });
}

Widget _app() {
  final client = MockClient((request) async {
    return http.Response(
      jsonEncode({
        'resources': {
          'programs': [
            {'id': 1, 'name': 'Informatique', 'class_count': 1},
          ],
          'classes': [
            {
              'id': 1,
              'name': 'L1',
              'program_id': 1,
              'program_name': 'Informatique',
              'enrolled_count': 1,
              'headcount': 30,
            },
          ],
          'periods': [],
          'subjects': [],
          'teachers': [],
          'students': [
            {
              'id': 1,
              'name': 'Aya Traoré',
              'matricule': 'ST001',
              'class_name': 'L1',
              'program_name': 'Informatique',
              'active': true,
            },
          ],
          'assignments': [],
          'evaluation_types': [],
        },
      }),
      200,
      headers: {'content-type': 'application/json; charset=utf-8'},
    );
  });

  return MaterialApp(
    theme: ThemeData(
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(54)),
      ),
    ),
    home: Scaffold(
      body: AdminManagementScreen(api: MobileApi(client: client)),
    ),
  );
}

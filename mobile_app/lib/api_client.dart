import 'dart:convert';
import 'dart:async';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

const apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://10.0.2.2:8000/api/mobile',
);

class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}

class MobileApi {
  MobileApi({http.Client? client})
      : _client = client ?? http.Client(),
        _storage = const FlutterSecureStorage();

  static const _tokenKey = 'gestion_notes_mobile_token';
  final http.Client _client;
  final FlutterSecureStorage _storage;
  String? _token;

  bool get isAuthenticated => _token != null;

  Future<void> restoreToken() async {
    _token = await _storage.read(key: _tokenKey);
  }

  Future<Map<String, dynamic>> login(String username, String password) async {
    final response = await _send(() => _client.post(
      _uri('auth/login/'),
      headers: const {'Content-Type': 'application/json'},
      body: jsonEncode({'username': username, 'password': password}),
    ));
    final data = _decode(response);
    final token = data['token'] as String?;
    final user = data['user'];
    if (response.statusCode < 200 ||
        response.statusCode >= 300 ||
        token == null ||
        user is! Map<String, dynamic>) {
      throw ApiException(
        data['error'] as String? ?? 'La connexion a échoué.',
        statusCode: response.statusCode,
      );
    }
    _token = token;
    await _storage.write(key: _tokenKey, value: token);
    return user;
  }

  Future<Map<String, dynamic>> getUser() async {
    final data = await get('auth/me/');
    return data['user'] as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> get(
    String path, {
    Map<String, String>? queryParameters,
  }) async {
    final response = await _send(() => _client.get(
      _uri(path, queryParameters: queryParameters),
      headers: _headers,
    ));
    return _check(response);
  }

  Future<Map<String, dynamic>> post(String path, Map<String, dynamic> body) async {
    final response = await _send(() => _client.post(
      _uri(path),
      headers: _headers,
      body: jsonEncode(body),
    ));
    return _check(response);
  }

  Future<http.Response> _send(Future<http.Response> Function() send) async {
    try {
      return await send();
    } on http.ClientException catch (error) {
      throw ApiException('Impossible de joindre le serveur : ${error.message}');
    } on TimeoutException {
      throw const ApiException('Le serveur met trop de temps à répondre.');
    }
  }

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        if (_token != null) 'Authorization': 'Bearer $_token',
      };

  Uri _uri(String path, {Map<String, String>? queryParameters}) {
    final base = Uri.parse(apiBaseUrl);
    final joined = '${base.toString().replaceFirst(RegExp(r'/$'), '')}/$path';
    return Uri.parse(joined).replace(queryParameters: queryParameters);
  }

  Map<String, dynamic> _check(http.Response response) {
    final data = _decode(response);
    if (response.statusCode == 401) {
      _token = null;
      unawaited(_storage.delete(key: _tokenKey));
    }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw ApiException(
        data['error'] as String? ?? 'Erreur du serveur.',
        statusCode: response.statusCode,
      );
    }
    return data;
  }

  Map<String, dynamic> _decode(http.Response response) {
    try {
      final decoded = jsonDecode(utf8.decode(response.bodyBytes));
      if (decoded is Map<String, dynamic>) return decoded;
    } on FormatException {
      throw ApiException('Réponse JSON invalide reçue du serveur.');
    }
    throw ApiException('Format de réponse inattendu.');
  }

  Future<void> logout() async {
    _token = null;
    await _storage.delete(key: _tokenKey);
  }
}

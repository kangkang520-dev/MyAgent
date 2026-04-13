import json
from flask import jsonify, Response

def success_json(data=None):
    return jsonify({"code": "success", "data": data})

def fail_json(message="error", code=400):
    return jsonify({"code": "fail", "message": message}), code

def sse_response(generator):
    """精髓：封装SSE流式响应头"""
    return Response(
        generator,
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
        }
    )
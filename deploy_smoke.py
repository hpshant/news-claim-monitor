"""Check the bundled model and local Flask routes during the build."""
import warnings
from sklearn.exceptions import InconsistentVersionWarning
from app import app, get_model
from core import predict

with warnings.catch_warnings():
    warnings.simplefilter('error', InconsistentVersionWarning)
    model = get_model()
print('Example model output:', predict(model, 'Example news headline'))
with app.test_client() as client:
    assert client.get('/').status_code == 200
    assert client.get('/api/status').get_json()['model_ready']
    response = client.post('/api/predict', json={'text': 'Example news headline'})
    assert response.status_code == 200
    assert response.get_json()['prediction'] in ('Fake-like', 'Real-like')
print('Deployment smoke check passed.')

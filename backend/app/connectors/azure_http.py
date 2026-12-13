"""HTTP transport and response helpers shared by the Azure integrations."""
import httpx


class AzureHttpClient(httpx.AsyncClient):
    def __init__(self, *, timeout, transport=None, token=None):
        super().__init__(
            timeout=timeout,
            transport=transport,
            auth=('', token) if token else None,
            headers={'Accept': 'application/json'},
            follow_redirects=False,
        )

    async def request(self, method, url, **kwargs):
        address = httpx.URL(url)
        params = dict(address.params)
        params.update(kwargs.pop('params', None) or {})
        params.setdefault('api-version', '7.1')
        return await super().request(method, address, params=params, **kwargs)


def azure_status(response):
    if response.status_code == 200:
        return 200
    if response.status_code in (203, 401, 403):
        return 403
    if response.status_code == 404:
        return 404
    return 502


def azure_object(response):
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError('Expected an Azure JSON object.')
    return payload

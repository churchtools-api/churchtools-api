//! Native part of the `churchtools-api-rs` Python package (module `churchtools_api`).
//!
//! Only transport lives here (HTTP, auth, errors, pagination); the typed API
//! and Pydantic models are generated Python in `churchtools_api`.

#[pyo3::pymodule]
mod _core {
    use std::time::Duration;

    use churchtools_api::{Error, Method, Upload};
    use pyo3::exceptions::PyValueError;
    use pyo3::prelude::*;
    use pyo3::types::PyBytes;

    /// The ChurchTools version that introduced an operation and the newest version known not to have it.
    type Since = (String, String);

    /// Converts a core error into the matching exception from `churchtools_api._errors`.
    fn to_py_err(py: Python<'_>, err: Error) -> PyErr {
        let result = (|| -> PyResult<PyErr> {
            let errors = py.import("churchtools_api._errors")?;
            let exc = match &err {
                Error::Api(api) => errors.call_method1(
                    "from_response",
                    (api.status, PyBytes::new(py, &api.body)),
                )?,
                Error::Decode { body, .. } => errors.call_method1(
                    "DecodeError",
                    (err.to_string(), PyBytes::new(py, body.as_bytes())),
                )?,
                Error::Redirect { status, location } => {
                    errors.call_method1("RedirectError", (err.to_string(), *status, location.clone()))?
                }
                Error::InvalidPath(_) | Error::InvalidToken | Error::InvalidBaseUrl(_) => {
                    errors.call_method1("InvalidArgument", (err.to_string(),))?
                }
                // A connect timeout is both; it counts as ConnectError (the host is unreachable).
                Error::Transport(e) if e.is_connect() => errors.call_method1("ConnectError", (err.to_string(),))?,
                Error::Transport(e) if e.is_timeout() => errors.call_method1("Timeout", (err.to_string(),))?,
                Error::NotSupported { since, server, api } => errors.call_method1(
                    "NotSupported",
                    (api.status, PyBytes::new(py, &api.body), since.clone(), server.version.clone(), server.build.clone()),
                )?,
                Error::ResponseTooLarge { limit } => {
                    errors.call_method1("ResponseTooLarge", (err.to_string(), *limit))?
                }
                Error::Transport(_) | Error::Read(_) => errors.call_method1("TransportError", (err.to_string(),))?,
                // `Error` is non-exhaustive; anything new is at least a ChurchToolsError.
                _ => errors.call_method1("ChurchToolsError", (err.to_string(),))?,
            };
            Ok(PyErr::from_value(exc))
        })();
        result.unwrap_or_else(|e| e)
    }

    /// `Client::explain` for operations that are newer than the oldest supported ChurchTools version.
    /// `since` is the version that introduced the operation and the newest version known not to have it.
    fn explain(client: &churchtools_api::Client, err: Error, since: Option<&Since>) -> Error {
        match since {
            Some((since, missing_in)) => client.explain(err, since, missing_in),
            None => err,
        }
    }

    fn parse_method(method: &str) -> PyResult<Method> {
        method.parse().map_err(|e: churchtools_api::InvalidMethod| PyValueError::new_err(e.to_string()))
    }

    /// `churchtools_api.InvalidArgument` (a `ValueError`) with `message`.
    fn invalid_argument(py: Python<'_>, message: String) -> PyErr {
        py.import("churchtools_api._errors")
            .and_then(|errors| errors.call_method1("InvalidArgument", (message,)))
            .map(PyErr::from_value)
            .unwrap_or_else(|e| e)
    }

    /// Seconds as a `Duration`; `Duration::from_secs_f64` would panic on
    /// negative, infinite or NaN values.
    fn seconds(py: Python<'_>, name: &str, value: f64) -> PyResult<Duration> {
        Duration::try_from_secs_f64(value).map_err(|_| {
            invalid_argument(py, format!("{name} must be a non-negative number of seconds, got {value}"))
        })
    }


    #[pyclass(frozen, module = "churchtools_api._core")]
    struct Client {
        inner: churchtools_api::Client,
    }

    #[pymethods]
    impl Client {
        #[new]
        #[allow(clippy::too_many_arguments)]
        #[pyo3(signature = (base_url, token=None, timeout=30.0, min_interval=None, allow_insecure_http=false, max_response_size=None, connect_timeout=None))]
        fn new(
            py: Python<'_>,
            base_url: &str,
            token: Option<String>,
            timeout: f64,
            min_interval: Option<f64>,
            allow_insecure_http: bool,
            max_response_size: Option<u64>,
            connect_timeout: Option<f64>,
        ) -> PyResult<Self> {
            let mut builder = churchtools_api::Client::builder(base_url);
            if let Some(connect) = connect_timeout {
                builder = builder.connect_timeout(seconds(py, "connect_timeout", connect)?);
            }
            let mut inner = builder
                .token(token)
                .timeout(seconds(py, "timeout", timeout)?)
                .allow_insecure_http(allow_insecure_http)
                .max_response_size(max_response_size.unwrap_or(churchtools_api::DEFAULT_MAX_RESPONSE_SIZE))
                .build()
                .map_err(|e| to_py_err(py, e))?;
            if let Some(interval) = min_interval {
                inner = inner.with_min_interval(seconds(py, "min_interval", interval)?);
            }
            Ok(Self { inner })
        }

        /// Logs in with username and password; returns a client using that person's login token.
        fn login_with_password(&self, py: Python<'_>, username: &str, password: &str) -> PyResult<Self> {
            py.detach(|| self.inner.login_with_password(username, password))
                .map(|inner| Self { inner })
                .map_err(|e| to_py_err(py, e))
        }

        #[getter]
        fn api_url(&self) -> &str {
            self.inner.api_url()
        }

        /// Version and build of ChurchTools on the server (`GET /info`, asked once).
        fn server_version(&self, py: Python<'_>) -> PyResult<(String, Option<String>)> {
            py.detach(|| self.inner.server_version()).map(|v| (v.version, v.build)).map_err(|e| to_py_err(py, e))
        }

        /// Sends a request; returns the raw body or raises an `ApiError`. `since` is the
        /// ChurchTools version that introduced the operation, if it is newer than the
        /// oldest supported one: a 404 or 405 from an older server then raises `NotSupported`.
        #[pyo3(signature = (method, path, query, body=None, since=None))]
        fn request<'py>(
            &self,
            py: Python<'py>,
            method: &str,
            path: &str,
            query: Vec<(String, String)>,
            body: Option<&str>,
            since: Option<Since>,
        ) -> PyResult<Bound<'py, PyBytes>> {
            let method = parse_method(method)?;
            // The body is JSON from `json.dumps`; it is sent without parsing it again.
            let result = py.detach(|| {
                self.inner
                    .request_json_bytes(method, path, &query, body.map(str::as_bytes))
                    .map_err(|e| explain(&self.inner, e, since.as_ref()))
            });
            match result {
                Ok(bytes) => Ok(PyBytes::new(py, &bytes)),
                Err(e) => Err(to_py_err(py, e)),
            }
        }

        /// Sends a multipart upload; `files` are `(filename, content, content_type)`.
        #[allow(clippy::too_many_arguments)]
        #[pyo3(signature = (method, path, query, form, file_field, files, since=None))]
        fn request_multipart<'py>(
            &self,
            py: Python<'py>,
            method: &str,
            path: &str,
            query: Vec<(String, String)>,
            form: Vec<(String, String)>,
            file_field: &str,
            files: Vec<(String, Bound<'py, PyBytes>, String)>,
            since: Option<Since>,
        ) -> PyResult<Bound<'py, PyBytes>> {
            let method = parse_method(method)?;
            // One copy out of the Python object (needed to release the GIL), none per retry.
            let files: Vec<Upload> = files
                .into_iter()
                .map(|(name, content, content_type)| Upload::new(name, content.as_bytes(), content_type))
                .collect();
            let result = py.detach(|| {
                self.inner
                    .request_multipart(method, path, &query, &form, file_field, &files)
                    .map_err(|e| explain(&self.inner, e, since.as_ref()))
            });
            match result {
                Ok(bytes) => Ok(PyBytes::new(py, &bytes)),
                Err(e) => Err(to_py_err(py, e)),
            }
        }

        /// Iterates over the raw bodies of all pages of a paginated GET endpoint.
        /// With `prefetch`, the next page is requested in a background thread
        /// (from the second page on) while Python works on the current one.
        #[pyo3(signature = (path, query, prefetch=true, since=None))]
        fn pages(&self, path: &str, query: Vec<(String, String)>, prefetch: bool, since: Option<Since>) -> Pages {
            Pages {
                inner: self.inner.pages(path, query).prefetch(prefetch),
                client: self.inner.clone(),
                since,
            }
        }
    }

    #[pyclass(module = "churchtools_api._core")]
    struct Pages {
        inner: churchtools_api::Pages,
        client: churchtools_api::Client,
        since: Option<Since>,
    }

    #[pymethods]
    impl Pages {
        fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
            slf
        }

        fn __next__<'py>(&mut self, py: Python<'py>) -> PyResult<Option<Bound<'py, PyBytes>>> {
            let (inner, client, since) = (&mut self.inner, &self.client, self.since.as_ref());
            match py.detach(|| inner.next().map(|page| page.map_err(|e| explain(client, e, since)))) {
                None => Ok(None),
                Some(Ok(bytes)) => Ok(Some(PyBytes::new(py, &bytes))),
                Some(Err(e)) => Err(to_py_err(py, e)),
            }
        }
    }
}

use generate::{Request, Response};
use lambda_runtime::{Error, LambdaEvent, run, service_fn, tracing};
use std::path::Path;

async fn handler(event: LambdaEvent<Request>) -> Result<Response, Error> {
    generate::generate(&event.payload, Path::new("/tmp/tpchgen")).await
}

#[tokio::main]
async fn main() -> Result<(), Error> {
    tracing::init_default_subscriber();
    run(service_fn(handler)).await
}

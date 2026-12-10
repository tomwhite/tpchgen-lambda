use generate::{Part, Request, Response, generate};
use std::path::{Path, PathBuf};

fn dir(name: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("generate-{}-{name}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    dir
}

fn request(table: &str, part: i32, output: &Path) -> Request {
    Request {
        part: Part {
            table: table.to_string(),
            part,
        },
        scale_factor: 0.01,
        parts: 2,
        output: format!("file://{}/", output.display()),
        compression: Some("ZSTD(1)".to_string()),
        row_group_bytes: None,
    }
}

#[tokio::test]
async fn writes_a_part_where_tpchgen_cli_would() {
    let (scratch, output) = (dir("scratch-lineitem"), dir("output-lineitem"));
    let response = generate(&request("lineitem", 2, &output), &scratch)
        .await
        .unwrap();

    let written = output.join("lineitem/lineitem.2.parquet");
    let bytes = std::fs::metadata(&written).unwrap().len();
    assert_eq!(
        response,
        Response {
            url: Some(format!(
                "file://{}/lineitem/lineitem.2.parquet",
                output.display()
            )),
            bytes,
        }
    );
    assert!(bytes > 0);
    assert!(!scratch.exists());
}

#[tokio::test]
async fn writes_nothing_for_a_part_with_no_rows() {
    let (scratch, output) = (dir("scratch-nation"), dir("output-nation"));
    let response = generate(&request("nation", 2, &output), &scratch)
        .await
        .unwrap();

    assert_eq!(
        response,
        Response {
            url: None,
            bytes: 0
        }
    );
    assert!(!output.exists());
}

#[tokio::test]
async fn refuses_an_unknown_table() {
    let (scratch, output) = (dir("scratch-unknown"), dir("output-unknown"));
    assert!(
        generate(&request("lineitems", 1, &output), &scratch)
            .await
            .is_err()
    );
}

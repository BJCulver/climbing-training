output "start_transcribe_function_name" {
  value = aws_lambda_function.start_transcribe.function_name
}

output "extract_function_name" {
  value = aws_lambda_function.extract.function_name
}

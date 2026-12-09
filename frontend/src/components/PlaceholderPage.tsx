import { Container, Heading, Text } from "@chakra-ui/react";

export function PlaceholderPage() {
  return (
    <Container py="10">
      <Heading as="h1" size="2xl">
        ai-trading-engine
      </Heading>
      <Text mt="2" color="fg.muted">
        Not connected to an engine yet.
      </Text>
    </Container>
  );
}

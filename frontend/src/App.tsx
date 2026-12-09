import { ChakraProvider, defaultSystem } from "@chakra-ui/react";
import { ErrorBoundary } from "./components/ErrorBoundary.tsx";
import { PlaceholderPage } from "./components/PlaceholderPage.tsx";

export function App() {
  return (
    <ErrorBoundary>
      <ChakraProvider value={defaultSystem}>
        <PlaceholderPage />
      </ChakraProvider>
    </ErrorBoundary>
  );
}

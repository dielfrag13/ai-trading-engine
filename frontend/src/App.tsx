import { ChakraProvider, defaultSystem } from "@chakra-ui/react";
import { PlaceholderPage } from "./components/PlaceholderPage.tsx";

export function App() {
  return (
    <ChakraProvider value={defaultSystem}>
      <PlaceholderPage />
    </ChakraProvider>
  );
}

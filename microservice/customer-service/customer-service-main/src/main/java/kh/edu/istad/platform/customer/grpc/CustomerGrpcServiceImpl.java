package kh.edu.istad.platform.customer.grpc;

import io.grpc.Status;
import io.grpc.stub.StreamObserver;
import kh.edu.istad.common.domain.valueobject.CustomerId;
import kh.edu.istad.platform.customer.domain.entity.Customer;
import kh.edu.istad.platform.customer.domain.usecase.QueryCustomerUseCase;
import lombok.RequiredArgsConstructor;
import net.devh.boot.grpc.server.service.GrpcService;
import reactor.core.publisher.Mono;
import vn.istad.common.grpc.customer.CustomerGrpcServiceGrpc;
import vn.istad.common.grpc.customer.CustomerRequest;
import vn.istad.common.grpc.customer.CustomerResponse;

@GrpcService
@RequiredArgsConstructor
public class CustomerGrpcServiceImpl extends CustomerGrpcServiceGrpc.CustomerGrpcServiceImplBase {

    private final QueryCustomerUseCase queryCustomerUseCase;

    @Override
    public void getCustomerById(CustomerRequest request, StreamObserver<CustomerResponse> responseObserver) {
        try {
            CustomerId customerId = new CustomerId(java.util.UUID.fromString(request.getId()));
            
            queryCustomerUseCase.findById(customerId)
                    .map(customer -> buildCustomerResponse(customer))
                    .defaultIfEmpty(buildNotFoundResponse(request.getId()))
                    .subscribe(
                            response -> {
                                responseObserver.onNext(response);
                                responseObserver.onCompleted();
                            },
                            error -> {
                                responseObserver.onError(
                                        Status.INTERNAL
                                                .withDescription("Error fetching customer: " + error.getMessage())
                                                .asRuntimeException()
                                );
                            }
                    );
        } catch (IllegalArgumentException e) {
            responseObserver.onError(
                    Status.INVALID_ARGUMENT
                            .withDescription("Invalid customer ID format: " + request.getId())
                            .asRuntimeException()
            );
        }
    }

    private CustomerResponse buildCustomerResponse(Customer customer) {
        String fullName = (customer.getGivenName() != null && customer.getFamilyName() != null)
                ? customer.getGivenName() + " " + customer.getFamilyName()
                : customer.getUsername();
        
        String email = customer.getEmail() != null 
                ? customer.getEmail().value() 
                : "";

        return CustomerResponse.newBuilder()
                .setId(customer.getId().value().toString())
                .setName(fullName)
                .setEmail(email)
                .build();
    }

    private CustomerResponse buildNotFoundResponse(String requestedId) {
        return CustomerResponse.newBuilder()
                .setId(requestedId)
                .setName("Customer not found")
                .setEmail("")
                .build();
    }
}